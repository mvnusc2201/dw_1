# Doggis Delivery — Evaluación 3

Arquitectura de microservicios en red privada (`internal: true`), control de acceso por rol y verbo HTTP, idempotencia, pagos sin duplicados y agregación GraphQL con límite de profundidad.

## Servicios y puertos
- **Expuestos al exterior:**
  - `frontend` (Nginx): `http://localhost:5500`
  - `api_gateway` (FastAPI): `http://localhost:8000`
- **Privados (sin puertos publicados al host, protegidos con `X-Internal-Key`):**
  - `auth_service`, `clients`, `inventory`, `orders`, `payments`, `graphql_gateway`, `mongodb`

## Puesta en marcha
1. Crear el archivo `.env` local a partir de la plantilla:
   ```powershell
   Copy-Item .env.example .env