"""Autenticación y autorización de dispositivos IoT.

Cada petición (salvo salud y documentación) debe traer:
    X-Device-ID: <uuid del dispositivo>
    X-API-Key:   <clave emitida por POST /api/devices/:id/api-key del REST>

La clave se compara contra el hash SHA-256 guardado en devices.api_key_hash.
Además, el dispositivo solo puede tocar datos de SU propietario (anti-IDOR).

DEVICE_AUTH_ENFORCED=true  -> rechaza con 401/403.
Cualquier otro valor       -> "modo sombra": no bloquea, solo registra en el log.
"""
import hashlib
import hmac
import logging
import os
import time
import uuid
from typing import Optional

from flask import g, jsonify, request

from shared.supabase.client import get_supabase_client

logger = logging.getLogger("geoentry.edge.auth")

PUBLIC_EXACT = {"/"}
PUBLIC_PREFIXES = ("/apidocs", "/apispec", "/flasgger_static", "/static")
CACHE_TTL_SECONDS = 60

# (device_id, hash_de_la_clave) -> (expira, dispositivo)
_cache: dict = {}


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def hash_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def _fetch_device(device_id: str) -> Optional[dict]:
    rows = (
        get_supabase_client()
        .table("devices")
        .select("id,profile_id,api_key_hash")
        .eq("id", device_id)
        .limit(1)
        .execute()
        .data
    )
    return rows[0] if rows else None


def _owner_of(table: str, column: str, row_id: str) -> Optional[str]:
    rows = (
        get_supabase_client()
        .table(table)
        .select(column)
        .eq("id", row_id)
        .limit(1)
        .execute()
        .data
    )
    return rows[0][column] if rows else None


def authenticate(device_id: Optional[str], api_key: Optional[str]) -> dict:
    if not device_id or not api_key:
        raise AuthError(401, "Missing X-Device-ID or X-API-Key")
    try:
        uuid.UUID(device_id)
    except ValueError:
        raise AuthError(401, "Invalid credentials")

    key_hash = hash_key(api_key)
    cached = _cache.get((device_id, key_hash))
    if cached and cached[0] > time.time():
        return cached[1]

    device = _fetch_device(device_id)
    stored = (device or {}).get("api_key_hash")
    # Mismo mensaje para "no existe", "sin clave" y "clave incorrecta": no revelar cuál.
    if not device or not stored or not hmac.compare_digest(key_hash, stored):
        raise AuthError(401, "Invalid credentials")

    if len(_cache) > 500:
        _cache.clear()
    _cache[(device_id, key_hash)] = (time.time() + CACHE_TTL_SECONDS, device)
    return device


def _forbid(message: str = "Forbidden") -> None:
    raise AuthError(403, message)


def _check_owner(table: str, column: str, row_id: str, profile_id: str, label: str) -> None:
    owner = _owner_of(table, column, row_id)
    # Si no existe, se deja pasar para que el controlador responda 404.
    if owner is not None and owner != profile_id:
        _forbid(f"{label} does not belong to this device owner")


def authorize(device: dict) -> None:
    profile_id = device["profile_id"]
    args = request.view_args or {}

    if args.get("device_id") and args["device_id"] != device["id"]:
        _forbid("Device mismatch")
    for key in ("user_id", "profile_id"):
        if args.get(key) and args[key] != profile_id:
            _forbid("Owner mismatch")
    if args.get("sensor_id"):
        _check_owner("sensors", "user_id", args["sensor_id"], profile_id, "Sensor")
    if args.get("location_id"):
        _check_owner("locations", "profile_id", args["location_id"], profile_id, "Location")
    if args.get("event_id"):
        _check_owner("proximity_events", "user_id", args["event_id"], profile_id, "Event")

    body = request.get_json(silent=True)
    if isinstance(body, dict):
        for key in ("user_id", "profile_id"):
            if body.get(key) and body[key] != profile_id:
                _forbid("Owner mismatch")
        if body.get("device_id") and body["device_id"] != device["id"]:
            _forbid("Device mismatch")
        if body.get("home_location_id"):
            _check_owner("locations", "profile_id", body["home_location_id"], profile_id, "Location")


def _enforced() -> bool:
    return os.environ.get("DEVICE_AUTH_ENFORCED", "").strip().lower() == "true"


def init_device_auth(app) -> None:
    @app.before_request
    def _device_guard():
        if request.method == "OPTIONS":
            return None
        path = request.path
        if path in PUBLIC_EXACT or path.startswith(PUBLIC_PREFIXES):
            return None

        try:
            device = authenticate(
                request.headers.get("X-Device-ID"), request.headers.get("X-API-Key")
            )
            g.device = device
            authorize(device)
            return None
        except AuthError as err:
            if _enforced():
                return jsonify({"error": err.message}), err.status
            logger.warning("[SOMBRA] %s %s habría sido rechazada: %s", request.method, path, err.message)
            return None
        except Exception:  # noqa: BLE001 - fallo de infraestructura (p. ej. Supabase caído)
            logger.exception("Error verificando credenciales del dispositivo")
            if _enforced():
                return jsonify({"error": "Authentication unavailable"}), 503
            return None
