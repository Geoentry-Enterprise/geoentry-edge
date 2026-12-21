"""Interface services for Locations context."""
from flask import Blueprint, request, jsonify
from locations.application.services import LocationApplicationService
from devices.interfaces.services import authenticate_device
from devices.application.services import DeviceApplicationService
from shared.errors import internal_error

location_api = Blueprint("location_api", __name__)
location_service = LocationApplicationService()
device_service = DeviceApplicationService()


@location_api.route("/api/v1/locations/<location_id>", methods=["GET"])
def get_location(location_id):
    """Get location by ID.
    ---
    tags:
      - Locations
    parameters:
      - in: path
        name: location_id
        required: true
        type: string
    responses:
      200:
        description: Location found
      404:
        description: Location not found
    """
    try:
        location = location_service.get_location(location_id)
        if not location:
            return jsonify({"error": "Location not found"}), 404
        return jsonify(location.to_dict()), 200
    except Exception as e:
        return internal_error(e)


@location_api.route("/api/v1/locations/profile/<profile_id>", methods=["GET"])
def get_locations_by_profile(profile_id):
    """Get locations by profile ID.
    ---
    tags:
      - Locations
    parameters:
      - in: path
        name: profile_id
        required: true
        type: string
    responses:
      200:
        description: Locations found
    """
    try:
        locations = location_service.get_locations_by_profile(profile_id)
        return jsonify([location.to_dict() for location in locations]), 200
    except Exception as e:
        return internal_error(e)


@location_api.route("/api/v1/locations/proximity-check", methods=["POST"])
def proximity_check():
    """Verificar proximidad a todas las ubicaciones configuradas para el dispositivo.
    ---
    tags:
      - Locations
    parameters:
      - name: X-Device-ID
        in: header
        type: string
        required: true
        description: ID único del dispositivo IoT
        example: "smart-band-001"
      - name: position
        in: body
        required: true
        description: Coordenadas actuales del dispositivo
        schema:
          type: object
          required:
            - latitude
            - longitude
            - profile_id
          properties:
            latitude:
              type: number
              format: float
              description: Latitud en grados decimales
              example: -12.12345
            longitude:
              type: number
              format: float
              description: Longitud en grados decimales
              example: -77.54321
            profile_id:
              type: string
              description: ID del perfil del usuario
              example: "user_123"
    responses:
      200:
        description: Verificación de proximidad exitosa
      400:
        description: Datos inválidos o faltantes
      401:
        description: Device ID faltante
      404:
        description: Dispositivo no encontrado
      500:
        description: Error interno del servidor
    """
    try:
        device_id = request.headers.get("X-Device-ID")
        if not device_id:
            return jsonify({"error": "Missing X-Device-ID header"}), 401

        # Verificar que el dispositivo existe
        if not authenticate_device(device_id):
            return jsonify({"error": "Device not found"}), 404

        data = request.get_json()
        latitude = data["latitude"]
        longitude = data["longitude"]
        profile_id = data["profile_id"]

        # Realizar verificación de proximidad
        results = location_service.check_proximity(latitude, longitude, profile_id)

        return jsonify({
            "device_id": device_id,
            "current_position": {"latitude": latitude, "longitude": longitude},
            "proximity_results": results
        }), 200

    except KeyError as e:
        return jsonify({"error": f"Missing required field: {str(e)}"}), 400
    except Exception as e:
        return internal_error(e)

