# Sistema Logístico · API Gateway

Punto de entrada único para la aplicación web.

Parte de [Sistema Logístico](https://github.com/Brian13b/SistemaLogistico), una plataforma de gestión de flotas basada en microservicios.

## Funcionalidades

- Enrutamiento hacia los servicios de gestión, facturación y tracking
- Validación de tokens JWT antes de reenviar las peticiones
- Límite de intentos de inicio de sesión
- Control de orígenes permitidos (CORS)

## Tecnologías

Python · FastAPI · HTTPX · PyJWT

## Ejecución local

El entorno completo se levanta desde [devops](https://github.com/Brian13b/SistemaLogistico-devops).

```bash
pip install -r requirements.txt
uvicorn main:app --port 8000
```

## Variables de entorno

| Variable | Descripción |
| :--- | :--- |
| `GESTION_SERVICE_URL` | URL del servicio de gestión |
| `FACTURACION_SERVICE_URL` | URL del servicio de facturación |
| `TRACKING_SERVICE_URL` | URL de la API de tracking |
| `JWT_SECRET_KEY` | Clave compartida entre los servicios |
| `ALLOWED_ORIGINS` | Orígenes permitidos, separados por coma |

---

## Autor

**Brian Battauz** · [GitHub](https://github.com/Brian13b)

Un desarrollo de **GB Soluciones Digitales** · Instagram: [@gbsolucionesdigitales](https://www.instagram.com/gbsolucionesdigitales)
