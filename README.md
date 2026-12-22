# GeoEntry Edge API

Puerta de entrada para los **dispositivos IoT** (ESP32) de GeoEntry. Solo los dispositivos la usan:
la app móvil y el frontend hablan con `geoentry-rest`. Es una API Flask pequeña que lee y escribe en
Supabase en nombre de un dispositivo autenticado.

## Autenticación de dispositivos
Todas las rutas (salvo `/` y la documentación) exigen:

```
X-Device-ID: <uuid del dispositivo>
X-API-Key:   <clave emitida por POST /api/devices/:id/api-key del REST>
```

- La clave se compara (tiempo constante) con `devices.api_key_hash`; la base nunca guarda la clave en claro.
- Un dispositivo solo puede tocar datos de **su propietario**: se verifican `user_id`/`profile_id`, `device_id`,
  `sensor_id`, `location_id`, `event_id` y los campos del cuerpo.
- Los errores de credenciales usan el mismo mensaje (`Invalid credentials`) para no revelar qué falló.
- Si Supabase no responde y la autenticación es obligatoria, responde `503` (falla cerrado).

`DEVICE_AUTH_ENFORCED=true` bloquea; cualquier otro valor es *modo sombra* (solo registra `[SOMBRA]`).

## Endpoints
| Método | Ruta | Uso |
|---|---|---|
| GET | `/` | Salud (público) |
| GET | `/apidocs/` | Swagger (público) |
| GET | `/api/v1/proximity-events/device/{device_id}` | Últimos eventos del dispositivo (lo consulta el ESP32) |
| GET | `/api/v1/proximity-events/user/{user_id}` · `/location/{location_id}` · `/{event_id}` | Consultas |
| POST | `/api/v1/proximity-events` | Registrar un evento |
| POST | `/api/v1/locations/proximity-check` | Calcular si una posición está dentro de las zonas |
| GET | `/api/v1/locations/{id}` · `/profile/{profile_id}` | Zonas del propietario |
| GET | `/sensors/user/{user_id}` · `/sensors/{id}` | Sensores |
| PATCH | `/sensors/{id}/status` | Encender/apagar un sensor |
| GET | `/devices/{id}` · `/devices/profile/{profile_id}` | Dispositivos |

Los tipos de evento son `enter`, `exit` y `stay` **en minúscula** (se aceptan en cualquier caso al recibirlos).
Crear, editar o borrar dispositivos y ubicaciones se hace en el REST, no aquí.

## Variables de entorno
Copia `.env.example`. **`SUPABASE_KEY` debe ser la `service_role`**: las tablas tienen RLS sin políticas
para `anon`, así que la anon key no puede leerlas.

## Ejecutar y probar
```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python run_dev.py                                     # desarrollo
python -m pytest -q                                   # 38 tests, sin tocar Supabase real
```
Producción: `gunicorn app:app -c gunicorn.conf.py` (el `Procfile` ya lo hace; respeta `$PORT`).

## Despliegue (Railway)
Servicio desde este repo, variables en el panel. Orden recomendado: desplegar con `DEVICE_AUTH_ENFORCED`
sin definir, volver a aprovisionar los ESP32 (reciben su clave desde la app) y entonces poner `true`.
