"""Fixtures: app Flask sin tocar Supabase real."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Credenciales falsas: ningún test debe hablar con Supabase de verdad.
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault(
    "SUPABASE_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiJ9.dGVzdA",
)


@pytest.fixture(scope="session")
def app():
    import shared.infrastructure.database as db

    db.init_db = lambda: True  # evita la llamada de red que app.py hace al importar
    import app as app_module

    app_module.app.config.update(TESTING=True)
    return app_module.app


@pytest.fixture()
def client(app):
    return app.test_client()
