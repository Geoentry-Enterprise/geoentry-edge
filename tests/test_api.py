import pytest

DEVICE = "7b4cdbcd-2bf0-4047-9355-05e33babf2c9"
USER = "dd380cd7-852b-4855-9c68-c45f71b62521"
BODY = {"latitude": -12.12, "longitude": -77.03, "profile_id": USER}


def test_health(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.get_json()["status"] == "healthy"


def test_proximity_check_requires_device_header(client):
    r = client.post("/api/v1/locations/proximity-check", json=BODY)
    assert r.status_code == 401


def test_proximity_check_unknown_device_is_404(client, monkeypatch):
    import locations.interfaces.services as mod

    monkeypatch.setattr(mod, "authenticate_device", lambda _id: False)
    r = client.post("/api/v1/locations/proximity-check", json=BODY, headers={"X-Device-ID": DEVICE})
    assert r.status_code == 404


def test_proximity_results_use_lowercase_event_types(client, monkeypatch):
    import locations.interfaces.services as mod

    monkeypatch.setattr(mod, "authenticate_device", lambda _id: True)
    monkeypatch.setattr(
        mod.location_service,
        "check_proximity",
        lambda lat, lon, pid: [{"event_type": "enter", "within_radius": True}],
    )
    r = client.post("/api/v1/locations/proximity-check", json=BODY, headers={"X-Device-ID": DEVICE})
    assert r.status_code == 200
    assert r.get_json()["proximity_results"][0]["event_type"] == "enter"


def test_internal_errors_do_not_leak_details(client, monkeypatch):
    import devices.interfaces.services as mod

    def boom(_id):
        raise RuntimeError('relation "profiles" does not exist (code 42P01) secret-db-detail')

    monkeypatch.setattr(mod.device_service, "get_device", boom)
    r = client.get(f"/devices/{DEVICE}")
    assert r.status_code == 500
    assert r.get_json() == {"error": "Internal server error"}
    assert "secret-db-detail" not in r.get_data(as_text=True)


def test_sensor_errors_use_envelope_and_do_not_leak(client, monkeypatch):
    import sensors.interfaces.services as mod

    def boom(*_a, **_k):
        raise RuntimeError("postgres password=hunter2")

    monkeypatch.setattr(mod.sensor_service, "get_sensors_by_user", boom, raising=False)
    r = client.get(f"/sensors/user/{USER}")
    assert r.status_code in (500, 400)
    assert "hunter2" not in r.get_data(as_text=True)
