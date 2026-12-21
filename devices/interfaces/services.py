"""Interface services for Devices context."""
from flask import Blueprint, request, jsonify
from devices.application.services import DeviceApplicationService
from shared.errors import internal_error

device_api = Blueprint("device_api", __name__)
device_service = DeviceApplicationService()


@device_api.route('/devices/<device_id>', methods=['GET'])
def get_device(device_id):
    """Get device by ID.
    ---
    tags:
      - Devices
    parameters:
      - in: path
        name: device_id
        required: true
        type: string
    responses:
      200:
        description: Device found
      404:
        description: Device not found
    """
    try:
        device = device_service.get_device(device_id)
        if not device:
            return jsonify({"error": "Device not found"}), 404
        return jsonify(device.to_dict()), 200
    except Exception as e:
        return internal_error(e)


@device_api.route('/devices/profile/<profile_id>', methods=['GET'])
def get_devices_by_profile(profile_id):
    """Get devices by profile ID.
    ---
    tags:
      - Devices
    parameters:
      - in: path
        name: profile_id
        required: true
        type: string
    responses:
      200:
        description: Devices found
    """
    try:
        devices = device_service.get_devices_by_profile(profile_id)
        return jsonify([device.to_dict() for device in devices]), 200
    except Exception as e:
        return internal_error(e)


def authenticate_device(device_id: str) -> bool:
    """Simple device authentication check."""
    return device_service.device_exists(device_id)