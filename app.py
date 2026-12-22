"""Flask application entry point for GeoEntry Edge API."""

from flask import Flask, request
import logging
import os

from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flasgger import Swagger
from werkzeug.middleware.proxy_fix import ProxyFix
from devices.interfaces.services import device_api
from locations.interfaces.services import location_api
from proximity_events.interfaces.services import proximity_event_api
from sensors.interfaces.services import sensor_api
from shared.infrastructure.database import init_db
from config import get_config
from shared.device_auth import init_device_auth

# Get configuration
config = get_config()

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())

app = Flask(__name__)
# Detrás del proxy de Railway: usar la IP real del cliente (necesario para el rate limit)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Los clientes de este servicio son ESP32 (no navegadores): CORS desactivado salvo
# que se declaren orígenes explícitos en ALLOWED_ORIGINS (separados por comas).
_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if _origins:
    CORS(app, origins=_origins)

# Límite de peticiones por IP (frena fuerza bruta contra X-API-Key). Memoria por proceso.
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[os.environ.get("RATE_LIMIT", "120 per minute")],
    storage_uri="memory://",
)
limiter.request_filter(lambda: request.path == "/")  # health check sin límite

init_device_auth(app)

# Swagger configuration
swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec_1',
            "route": '/apispec_1.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/"
}

swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "GeoEntry Edge API",
        "description": "API Edge para gestión de dispositivos IoT, ubicaciones y eventos de proximidad",
        "version": "1.0.0",
        "contact": {
            "name": "GeoEntry Team",
            "email": "support@geoentry.com"
        }
    },
    "basePath": "/",
    "securityDefinitions": {
        "DeviceAuth": {
            "type": "apiKey",
            "name": "X-Device-ID",
            "in": "header",
            "description": "ID del dispositivo IoT"
        },
        "ApiKeyAuth": {
            "type": "apiKey", 
            "name": "X-API-Key",
            "in": "header",
            "description": "Clave API del dispositivo"
        }
    },
    "security": [
        {"DeviceAuth": [], "ApiKeyAuth": []}
    ],
    "tags": [
        {
            "name": "Health",
            "description": "Endpoints de estado del servicio"
        },
        {
            "name": "Locations",
            "description": "Gestión de ubicaciones y verificación de proximidad"
        },
        {
            "name": "Proximity Events", 
            "description": "Manejo de eventos de proximidad"
        },
        {
            "name": "Sensors",
            "description": "Gestión de sensores y dispositivos inteligentes"
        }
    ]
}

# La documentación expone toda la superficie del API: solo si ENABLE_DOCS=true
if os.environ.get("ENABLE_DOCS", "").strip().lower() == "true":
    Swagger(app, config=swagger_config, template=swagger_template)

app.register_blueprint(device_api)
app.register_blueprint(location_api)
app.register_blueprint(proximity_event_api)
app.register_blueprint(sensor_api)

# Test Supabase connection at startup
init_db()

@app.route('/')
def health_check():
    """Health check endpoint para Render y monitoreo del servicio.
    ---
    tags:
      - Health
    responses:
      200:
        description: Servicio funcionando correctamente
        schema:
          type: object
          properties:
            status:
              type: string
              example: "healthy"
            service:
              type: string
              example: "GeoEntry Edge API"
            version:
              type: string
              example: "1.0.0"
    """
    return {
        "status": "healthy", 
        "service": "GeoEntry Edge API",
        "version": "1.0.0"
    }, 200

if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)