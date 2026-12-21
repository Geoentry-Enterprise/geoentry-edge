"""Manejo uniforme de errores: nunca devolver detalles internos al cliente."""
import logging

from flask import jsonify

logger = logging.getLogger("geoentry.edge")


def internal_error(exc: Exception, *, envelope: bool = False):
    """Registra la excepción completa en el log y responde un 500 genérico.

    Antes se devolvía str(exc), lo que filtraba mensajes de la base de datos
    (nombres de tablas, códigos de Postgres, etc.) a cualquier cliente.
    """
    logger.exception("Error no controlado: %s", exc)
    body = {"error": "Internal server error"}
    if envelope:
        body = {"success": False, **body}
    return jsonify(body), 500
