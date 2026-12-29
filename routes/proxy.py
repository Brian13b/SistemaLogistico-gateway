from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import Response
import httpx
import logging
import time
from collections import defaultdict, deque
from urllib.parse import parse_qs, urlsplit, urlunsplit
from typing import Dict, Any
from config import settings
from middleware.auth import get_current_user

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()
client = httpx.AsyncClient(timeout=settings.REQUEST_TIMEOUT)

ROUTE_MAPPING = {
    # Rutas de Gestión
    "conductores": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/conductores"
    },
    "vehiculos": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/vehiculos"
    },
    "clientes": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/clientes"
    },
    "viajes": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/viajes"
    },
    "documentos_conductores": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/documentos_conductores"
    },
    "documentos_vehiculos": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/documentos_vehiculos"
    },
    "documentos_viajes": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/documentos_viajes"
    },

    # Rutas de Autenticación
    "auth": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "auth"
    },

    "users": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "auth"
    },

    # Rutas de Seguimiento
    "tracker": {
        "service_url": settings.TRACKING_SERVICE_URL,
        "target_path": "api",
    },
    "dispositivos": {
        "service_url": settings.TRACKING_SERVICE_URL,
        "target_path": "api/dispositivos",
    },

    # Rutas de Facturación
    "facturas": {
        "service_url": settings.FACTURACION_SERVICE_URL,
        "target_path": "api/facturas"
    },

    # Rutas de reportes y finanzas
    "finanzas": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/finanzas"
    },
    "gastos": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/gastos"
    },
    "ingresos": {
        "service_url": settings.GESTION_SERVICE_URL,
        "target_path": "api/ingresos"
    },
}

# Cabeceras propias de cada conexión: no se reenvían
CABECERAS_EXCLUIDAS = {"host", "content-length", "accept-encoding", "connection", "transfer-encoding", "content-encoding", "server", "date"}
RUTAS_LIMITADAS = {"login", "request-password-reset", "reset-password"}
_intentos: Dict[str, deque] = defaultdict(deque)


def _clave_intento(path: str, request: Request, cuerpo: bytes) -> str:
    # El último valor de X-Forwarded-For lo agrega el proxy del hosting; el resto lo controla el cliente
    reenviado = request.headers.get("x-forwarded-for", "")
    ip = reenviado.split(",")[-1].strip() if reenviado else (request.client.host if request.client else "?")
    usuario = ""
    if path == "login":
        usuario = parse_qs(cuerpo.decode("utf-8", "ignore")).get("username", [""])[0].lower()
    return f"{path}|{ip}|{usuario}"


def _bloqueado(clave: str) -> bool:
    cola, ahora = _intentos[clave], time.monotonic()
    while cola and ahora - cola[0] > settings.LOGIN_WINDOW_SECONDS:
        cola.popleft()
    return len(cola) >= settings.LOGIN_MAX_ATTEMPTS


async def proxy_request(service_url: str, target_path: str, remaining_path: str, request: Request) -> Response:
    base = f"{service_url.rstrip('/')}/{target_path}"
    # La barra final se respeta: forma parte de algunas rutas
    target_url = f"{base}/{remaining_path}" if remaining_path else base
    if not remaining_path and request.url.path.endswith("/"):
        target_url += "/"  # evita que el servicio redirija y la petición se haga dos veces

    headers = {k: v for k, v in request.headers.items() if k.lower() not in CABECERAS_EXCLUIDAS}
    headers["Accept-Encoding"] = "identity"

    try:
        cuerpo = await request.body()
        response = await client.request(
            method=request.method, url=target_url, headers=headers,
            content=cuerpo, params=request.query_params, follow_redirects=False
        )
        # Redirección por la barra final: se sigue contra la URL configurada del servicio.
        # Detrás de un proxy llega como http:// y seguirla tal cual descartaría el token.
        if response.status_code in (301, 307, 308) and response.headers.get("location"):
            destino = urlsplit(response.headers["location"])
            origen = urlsplit(service_url)
            url = urlunsplit((origen.scheme, origen.netloc, destino.path, destino.query, ""))
            response = await client.request(method=request.method, url=url, headers=headers, content=cuerpo, follow_redirects=False)
    except httpx.TimeoutException:
        logger.error(f"Timeout en {target_url}")
        raise HTTPException(status_code=504, detail="El servicio tardó demasiado en responder. Probá de nuevo.")
    except httpx.HTTPError as e:
        logger.error(f"Servicio no disponible en {target_url}: {e}")
        raise HTTPException(status_code=503, detail="El servicio no está disponible en este momento.")

    return Response(
        content=response.content,
        status_code=response.status_code,
        headers={k: v for k, v in response.headers.items() if k.lower() not in CABECERAS_EXCLUIDAS and not k.lower().startswith("access-control-")},
    )

# Rutas principales
@router.api_route("/api/{route_name:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def proxy_api_routes(route_name: str, request: Request, current_user: Dict[str, Any] = Depends(get_current_user)):
    path_parts = route_name.split('/', 1)
    base_route = path_parts[0]
    remaining_path = path_parts[1] if len(path_parts) > 1 else ""

    if ".." in remaining_path.split("/"):
        raise HTTPException(status_code=400, detail="Ruta inválida")
    if not (route_config := ROUTE_MAPPING.get(base_route)):
        raise HTTPException(status_code=404, detail=f"Ruta /api/{base_route} no encontrada")

    return await proxy_request(route_config["service_url"], route_config["target_path"], remaining_path, request)

@router.api_route("/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def proxy_auth_routes(path: str, request: Request):
    if ".." in path.split("/"):
        raise HTTPException(status_code=400, detail="Ruta inválida")
    auth_config = ROUTE_MAPPING["auth"]

    clave = None
    if request.method == "POST" and path.rstrip("/") in RUTAS_LIMITADAS:
        clave = _clave_intento(path.rstrip("/"), request, await request.body())
        if _bloqueado(clave):
            raise HTTPException(status_code=429, detail="Demasiados intentos. Esperá unos minutos.")

    respuesta = await proxy_request(auth_config["service_url"], auth_config["target_path"], path, request)

    if clave:
        if path.rstrip("/") == "login" and respuesta.status_code == 200:
            _intentos.pop(clave, None)
        else:
            _intentos[clave].append(time.monotonic())
    return respuesta

def setup_proxy_routes(app):
    """Integración con FastAPI"""
    app.include_router(router)

    @app.on_event("shutdown")
    async def shutdown():
        await client.aclose()
