import uuid

import pytest

from shared import device_auth

U1 = "dd380cd7-852b-4855-9c68-c45f71b62521"
U2 = "11111111-2222-4333-8444-555555555555"
D1 = "7b4cdbcd-2bf0-4047-9355-05e33babf2c9"   # dispositivo de U1, con clave
D2 = "99999999-aaaa-4bbb-8ccc-dddddddddddd"   # dispositivo de U2
D_NOKEY = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"  # sin clave emitida
KEY = "clave-secreta-del-dispositivo-1"
S1, S2 = "s1111111-0000-4000-8000-000000000001", "s2222222-0000-4000-8000-000000000002"
L1, L2 = "l1111111-0000-4000-8000-000000000001", "l2222222-0000-4000-8000-000000000002"

DEVICES = {
    D1: {"id": D1, "profile_id": U1, "api_key_hash": device_auth.hash_key(KEY)},
    D2: {"id": D2, "profile_id": U2, "api_key_hash": device_auth.hash_key("otra-clave")},
    D_NOKEY: {"id": D_NOKEY, "profile_id": U1, "api_key_hash": None},
}
OWNERS = {("sensors", S1): U1, ("sensors", S2): U2, ("locations", L1): U1, ("locations", L2): U2}


@pytest.fixture(autouse=True)
def fake_backend(monkeypatch):
    device_auth._cache.clear()
    monkeypatch.setattr(device_auth, "_fetch_device", lambda device_id: DEVICES.get(device_id))
    monkeypatch.setattr(device_auth, "_owner_of", lambda table, col, row_id: OWNERS.get((table, row_id)))


@pytest.fixture()
def enforced(monkeypatch):
    monkeypatch.setenv("DEVICE_AUTH_ENFORCED", "true")


def creds(device=D1, key=KEY):
    return {"X-Device-ID": device, "X-API-Key": key}


def blocked(resp):
    return resp.status_code in (401, 403, 503)


# ----------------------------------------------------------------- autenticación
def test_health_and_docs_stay_public(client, enforced):
    assert client.get("/").status_code == 200
    assert client.get("/apispec_1.json").status_code != 401


def test_options_preflight_is_not_blocked(client, enforced):
    assert client.options(f"/sensors/user/{U1}").status_code != 401


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Device-ID": D1},
        {"X-API-Key": KEY},
        creds(device="no-es-un-uuid"),
        creds(device=str(uuid.uuid4())),   # dispositivo inexistente
        creds(device=D_NOKEY),             # existe, pero sin clave emitida
        creds(key="clave-incorrecta"),
    ],
)
def test_bad_credentials_are_401(client, enforced, headers):
    r = client.get(f"/sensors/user/{U1}", headers=headers)
    assert r.status_code == 401


def test_error_message_does_not_reveal_which_part_failed(client, enforced):
    unknown = client.get(f"/sensors/user/{U1}", headers=creds(device=str(uuid.uuid4()))).get_json()
    wrong_key = client.get(f"/sensors/user/{U1}", headers=creds(key="x")).get_json()
    assert unknown == wrong_key == {"error": "Invalid credentials"}


def test_valid_credentials_pass_the_guard(client, enforced):
    r = client.get(f"/sensors/user/{U1}", headers=creds())
    assert not blocked(r)


def test_key_of_another_device_does_not_work(client, enforced):
    r = client.get(f"/sensors/user/{U2}", headers=creds(device=D2, key=KEY))
    assert r.status_code == 401


def test_successful_auth_is_cached(client, enforced, monkeypatch):
    calls = []

    def fetch(device_id):
        calls.append(device_id)
        return DEVICES[device_id]

    monkeypatch.setattr(device_auth, "_fetch_device", fetch)
    client.get(f"/sensors/user/{U1}", headers=creds())
    client.get(f"/sensors/user/{U1}", headers=creds())
    assert calls == [D1]


# ----------------------------------------------------------------- autorización
def test_cannot_read_another_users_sensors(client, enforced):
    assert client.get(f"/sensors/user/{U2}", headers=creds()).status_code == 403


def test_cannot_read_events_of_another_device(client, enforced):
    r = client.get(f"/api/v1/proximity-events/device/{D2}", headers=creds())
    assert r.status_code == 403


def test_own_events_are_allowed(client, enforced):
    r = client.get(f"/api/v1/proximity-events/device/{D1}", headers=creds())
    assert not blocked(r)


def test_sensor_status_only_for_own_sensors(client, enforced):
    own = client.patch(f"/sensors/{S1}/status", json={"isActive": True}, headers=creds())
    other = client.patch(f"/sensors/{S2}/status", json={"isActive": True}, headers=creds())
    assert not blocked(own)
    assert other.status_code == 403


def test_body_cannot_impersonate_another_owner_or_device(client, enforced):
    base = {
        "type": "enter", "latitude": 1, "longitude": 1, "distance": 1,
        "home_location_name": "Casa", "home_location_id": L1, "device_id": D1, "user_id": U1,
    }
    ok = client.post("/api/v1/proximity-events", json=base, headers=creds())
    assert not blocked(ok)
    for patch in ({"user_id": U2}, {"device_id": D2}, {"home_location_id": L2}):
        r = client.post("/api/v1/proximity-events", json={**base, **patch}, headers=creds())
        assert r.status_code == 403, patch


def test_removed_endpoints_no_longer_exist(client, enforced):
    assert client.post("/devices", json={}, headers=creds()).status_code in (404, 405)
    assert client.delete(f"/devices/{D1}", headers=creds()).status_code in (404, 405)
    assert client.post("/api/v1/locations", json={}, headers=creds()).status_code in (404, 405)


# ----------------------------------------------------------------- modos de operación
def test_shadow_mode_does_not_block(client, monkeypatch):
    monkeypatch.delenv("DEVICE_AUTH_ENFORCED", raising=False)
    assert not blocked(client.get(f"/sensors/user/{U1}"))
    assert not blocked(client.get(f"/sensors/user/{U2}", headers=creds()))


def test_infrastructure_failure_fails_closed_when_enforced(client, enforced, monkeypatch):
    def boom(_id):
        raise RuntimeError("supabase caido")

    monkeypatch.setattr(device_auth, "_fetch_device", boom)
    r = client.get(f"/sensors/user/{U1}", headers=creds())
    assert r.status_code == 503
    assert "supabase" not in r.get_data(as_text=True).lower()


def test_infrastructure_failure_does_not_block_in_shadow_mode(client, monkeypatch):
    monkeypatch.delenv("DEVICE_AUTH_ENFORCED", raising=False)

    def boom(_id):
        raise RuntimeError("supabase caido")

    monkeypatch.setattr(device_auth, "_fetch_device", boom)
    assert not blocked(client.get(f"/sensors/user/{U1}", headers=creds()))
