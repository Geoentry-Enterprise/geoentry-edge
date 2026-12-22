"""CORS cerrado, docs desactivadas por defecto y rate limit activo."""
import importlib


def _load_app(monkeypatch, **env):
    for k in ("ALLOWED_ORIGINS", "ENABLE_DOCS", "RATE_LIMIT", "DEVICE_AUTH_ENFORCED"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import app as app_module
    return importlib.reload(app_module).app


def test_docs_off_by_default(monkeypatch):
    client = _load_app(monkeypatch).test_client()
    assert client.get("/apidocs/").status_code == 404


def test_docs_on_when_enabled(monkeypatch):
    client = _load_app(monkeypatch, ENABLE_DOCS="true").test_client()
    assert client.get("/apispec_1.json").status_code == 200


def test_no_cors_headers_by_default(monkeypatch):
    client = _load_app(monkeypatch).test_client()
    r = client.get("/", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in r.headers


def test_rate_limit_blocks_excess(monkeypatch):
    client = _load_app(
        monkeypatch, RATE_LIMIT="3 per minute", DEVICE_AUTH_ENFORCED="true"
    ).test_client()
    codes = [client.get("/sensors/user/x").status_code for _ in range(6)]
    assert 429 in codes
