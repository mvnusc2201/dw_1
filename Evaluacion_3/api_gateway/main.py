import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth_service:8100")
CLIENTS_SERVICE_URL = os.getenv("CLIENTS_SERVICE_URL", "http://clients:9101")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory:9102")
ORDERS_SERVICE_URL = os.getenv("ORDERS_SERVICE_URL", "http://orders:9103")
PAYMENTS_SERVICE_URL = os.getenv("PAYMENTS_SERVICE_URL", "http://payments:9104")
GRAPHQL_SERVICE_URL = os.getenv("GRAPHQL_SERVICE_URL", "http://graphql_gateway:9105")

AUTH_INTERNAL_KEY = os.getenv("AUTH_INTERNAL_KEY", "")
CLIENTS_INTERNAL_KEY = os.getenv("CLIENTS_INTERNAL_KEY", "")
INVENTORY_INTERNAL_KEY = os.getenv("INVENTORY_INTERNAL_KEY", "")
ORDERS_INTERNAL_KEY = os.getenv("ORDERS_INTERNAL_KEY", "")
PAYMENTS_INTERNAL_KEY = os.getenv("PAYMENTS_INTERNAL_KEY", "")
GRAPHQL_INTERNAL_KEY = os.getenv("GRAPHQL_INTERNAL_KEY", "")

COOKIE_NAME = "session_token"
FRONTEND_DIR = Path(
    os.getenv("FRONTEND_DIR", Path(__file__).resolve().parent.parent / "frontend")
)

ALLOWED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=10.0) as http_client:
        app.state.http = http_client
        yield


app = FastAPI(title="Doggis - API Gateway", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Idempotency-Key", "X-Correlation-Id"],
)


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    incoming = request.headers.get("X-Correlation-Id", "").strip()
    corr_id = incoming[:64] if incoming else f"corr-{uuid4().hex[:12]}"
    request.state.correlation_id = corr_id
    response = await call_next(request)
    response.headers["X-Correlation-Id"] = corr_id
    return response


@dataclass
class AuthContext:
    user_id: str
    username: str
    roles: list[str]
    correlation_id: str

    def headers_for(self, internal_key: str, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "X-Internal-Key": internal_key,
            "X-Authenticated-User-Id": self.user_id,
            "X-Authenticated-User": self.username,
            "X-Authenticated-Roles": ",".join(self.roles),
            "X-Correlation-Id": self.correlation_id,
        }
        if extra:
            headers.update(extra)
        return headers


def _extract_detail(upstream: httpx.Response, fallback: str) -> str:
    try:
        data = upstream.json()
        if isinstance(data, dict) and data.get("detail"):
            return str(data["detail"])
    except ValueError:
        pass
    return fallback


def _raise_for_upstream(upstream: httpx.Response, fallback: str) -> None:
    if upstream.status_code >= 400:
        status = upstream.status_code if upstream.status_code < 500 else 502
        raise HTTPException(status_code=status, detail=_extract_detail(upstream, fallback))


async def require_auth(request: Request) -> AuthContext:
    corr_id = getattr(request.state, "correlation_id", "sin-corr-id")
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        print(f"[API GATEWAY] Rechazado (401) corr={corr_id}: sin cookie en {request.method} {request.url.path}")
        raise HTTPException(
            status_code=401,
            detail="No autenticado: falta la cookie de sesion",
            headers={"WWW-Authenticate": "Cookie"},
        )

    try:
        print(
            f"[API GATEWAY] Validando sesion con Auth Service corr={corr_id} "
            f"para {request.method} {request.url.path}"
        )
        resp = await request.app.state.http.post(
            f"{AUTH_SERVICE_URL}/auth/introspect",
            json={"token": token},
            headers={
                "X-Internal-Key": AUTH_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Auth Service no disponible") from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Sesion no valida")

    data = resp.json()
    if not data.get("active"):
        print(f"[API GATEWAY] Sesion invalida o expirada corr={corr_id}")
        raise HTTPException(
            status_code=401,
            detail="Sesion invalida o expirada",
            headers={"WWW-Authenticate": "Cookie"},
        )

    print(
        f"[API GATEWAY] Sesion validada corr={corr_id} -> "
        f"usuario='{data['username']}', roles={data.get('roles', [])}"
    )
    return AuthContext(
        user_id=data["user_id"],
        username=data["username"],
        roles=data.get("roles", []),
        correlation_id=corr_id,
    )


class ProductoCreateRequest(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    descripcion: str | None = Field(default="", max_length=300)
    precio: int = Field(gt=0, le=500000)
    stock: int = Field(default=0, ge=0, le=100000)
    disponible: bool = True


class ProductoUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=100)
    descripcion: str | None = Field(default=None, max_length=300)
    precio: int | None = Field(default=None, gt=0, le=500000)
    stock: int | None = Field(default=None, ge=0, le=100000)
    disponible: bool | None = None


class CrearPedidoRequest(BaseModel):
    producto_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")
    cantidad: int = Field(ge=1, le=50)


class ActualizarEstadoPedidoRequest(BaseModel):
    estado: str


class CrearPagoRequest(BaseModel):
    pedido_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")


class ClienteCreateRequest(BaseModel):
    user_id: str = Field(min_length=3, max_length=70)
    nombre: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefono: str = Field(pattern=r"^\+569\d{8}$")
    direccion: str | None = Field(default=None, max_length=200)


class ClienteUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    telefono: str | None = Field(default=None, pattern=r"^\+569\d{8}$")
    direccion: str | None = Field(default=None, max_length=200)


class GraphQLRequest(BaseModel):
    query: str
    variables: dict[str, Any] | None = None
    operationName: str | None = None


@app.get("/health")
def health():
    return {"service": "api-gateway", "status": "ok"}


# --------------------------------------------------------------------------
# AUTH
# --------------------------------------------------------------------------
@app.post("/auth/register", status_code=201)
async def gateway_register(request: Request):
    corr_id = request.state.correlation_id
    try:
        upstream = await request.app.state.http.post(
            f"{AUTH_SERVICE_URL}/auth/register",
            content=await request.body(),
            headers={
                "Content-Type": "application/json",
                "X-Internal-Key": AUTH_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Auth Service no disponible") from exc

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json",
        headers={"Cache-Control": "no-store"},
    )


@app.post("/auth/login")
async def gateway_login(request: Request):
    corr_id = request.state.correlation_id
    client_ip = request.client.host if request.client else "unknown"
    try:
        upstream = await request.app.state.http.post(
            f"{AUTH_SERVICE_URL}/auth/login",
            content=await request.body(),
            headers={
                "Content-Type": "application/json",
                "X-Internal-Key": AUTH_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
                "X-Forwarded-For": client_ip,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Auth Service no disponible") from exc

    response = Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json",
    )
    for cookie in upstream.headers.get_list("set-cookie"):
        response.raw_headers.append((b"set-cookie", cookie.encode("latin-1")))
    return response


@app.get("/auth/me")
async def gateway_me(ctx: AuthContext = Depends(require_auth)):
    return {
        "authenticated": True,
        "user_id": ctx.user_id,
        "username": ctx.username,
        "roles": ctx.roles,
    }


@app.post("/auth/logout")
async def gateway_logout(request: Request):
    corr_id = request.state.correlation_id
    token = request.cookies.get(COOKIE_NAME)

    if not token:
        response = Response(content='{"detail":"Sesion cerrada"}', media_type="application/json")
        response.delete_cookie(COOKIE_NAME, path="/")
        return response

    try:
        upstream = await request.app.state.http.post(
            f"{AUTH_SERVICE_URL}/auth/logout",
            cookies={COOKIE_NAME: token},
            json={"token": token},
            headers={
                "X-Internal-Key": AUTH_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Auth Service no disponible") from exc

    response = Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json" if upstream.content else None,
    )
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


# --------------------------------------------------------------------------
# INVENTORY (/api/v1/products)
# --------------------------------------------------------------------------
@app.get("/api/v1/products")
async def list_products(request: Request):
    corr_id = request.state.correlation_id
    try:
        respuesta = await request.app.state.http.get(
            f"{INVENTORY_SERVICE_URL}/productos",
            headers={
                "X-Internal-Key": INVENTORY_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    _raise_for_upstream(respuesta, "Error al consultar el inventario")
    productos = respuesta.json()
    return {
        "products": [
            {
                "id": p.get("id"),
                "name": p.get("nombre"),
                "description": p.get("descripcion"),
                "price_clp": p.get("precio"),
                "stock": p.get("stock"),
                "available": p.get("disponible", False),
            }
            for p in productos
        ]
    }


@app.get("/api/v1/products/{producto_id}")
async def get_product(producto_id: str, request: Request):
    corr_id = request.state.correlation_id
    try:
        respuesta = await request.app.state.http.get(
            f"{INVENTORY_SERVICE_URL}/productos/{producto_id}",
            headers={
                "X-Internal-Key": INVENTORY_INTERNAL_KEY,
                "X-Correlation-Id": corr_id,
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    _raise_for_upstream(respuesta, "Error al consultar el producto")
    return {"product": respuesta.json()}


@app.post("/api/v1/products", status_code=201)
async def create_product(
    body: ProductoCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando POST /productos corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.post(
            f"{INVENTORY_SERVICE_URL}/productos",
            json=body.model_dump(),
            headers=ctx.headers_for(INVENTORY_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible crear el producto")
    return {"created": upstream.json()}


@app.put("/api/v1/products/{producto_id}")
async def update_product(
    producto_id: str,
    body: ProductoUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando PUT /productos/{producto_id} corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.put(
            f"{INVENTORY_SERVICE_URL}/productos/{producto_id}",
            json=body.model_dump(exclude_none=True),
            headers=ctx.headers_for(INVENTORY_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible actualizar el producto")
    return {"updated": upstream.json()}


@app.delete("/api/v1/products/{producto_id}")
async def delete_product(
    producto_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando DELETE /productos/{producto_id} corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.delete(
            f"{INVENTORY_SERVICE_URL}/productos/{producto_id}",
            headers=ctx.headers_for(INVENTORY_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible eliminar el producto")
    return upstream.json()


# --------------------------------------------------------------------------
# ORDERS (/api/v1/orders)
# --------------------------------------------------------------------------
@app.get("/api/v1/orders")
async def list_orders(
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando GET /pedidos corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.get(
            f"{ORDERS_SERVICE_URL}/pedidos",
            headers=ctx.headers_for(ORDERS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando pedidos")
    return {"orders": upstream.json()}


@app.get("/api/v1/orders/{pedido_id}")
async def get_order(
    pedido_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando GET /pedidos/{pedido_id} corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.get(
            f"{ORDERS_SERVICE_URL}/pedidos/{pedido_id}",
            headers=ctx.headers_for(ORDERS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando pedido")
    return {"order": upstream.json()}


@app.post("/api/v1/orders", status_code=201)
async def create_order(
    request: Request,
    response: Response,
    body: CrearPedidoRequest,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando POST /pedidos corr={ctx.correlation_id} usuario='{ctx.username}'")
    extra = {"X-Idempotency-Key": x_idempotency_key} if x_idempotency_key else None
    try:
        upstream = await request.app.state.http.post(
            f"{ORDERS_SERVICE_URL}/pedidos",
            json={"producto_id": body.producto_id, "cantidad": body.cantidad},
            headers=ctx.headers_for(ORDERS_INTERNAL_KEY, extra=extra),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible crear el pedido")
    response.status_code = upstream.status_code
    return {"created": upstream.json()}


@app.put("/api/v1/orders/{pedido_id}/status")
async def update_order_status(
    pedido_id: str,
    body: ActualizarEstadoPedidoRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(
        f"[API GATEWAY] Enrutando PUT /pedidos/{pedido_id}/estado corr={ctx.correlation_id} "
        f"usuario='{ctx.username}'"
    )
    try:
        upstream = await request.app.state.http.put(
            f"{ORDERS_SERVICE_URL}/pedidos/{pedido_id}/estado",
            json=body.model_dump(),
            headers=ctx.headers_for(ORDERS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible actualizar el estado del pedido")
    return {"updated": upstream.json()}


@app.delete("/api/v1/orders/{pedido_id}")
async def delete_order(
    pedido_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando DELETE /pedidos/{pedido_id} corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.delete(
            f"{ORDERS_SERVICE_URL}/pedidos/{pedido_id}",
            headers=ctx.headers_for(ORDERS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible eliminar el pedido")
    return upstream.json()


# --------------------------------------------------------------------------
# CLIENTS (/api/v1/clients)
# --------------------------------------------------------------------------
@app.get("/api/v1/clients")
async def list_clients(
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.get(
            f"{CLIENTS_SERVICE_URL}/clientes",
            headers=ctx.headers_for(CLIENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Clients Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando clientes")
    return {"clients": upstream.json()}


@app.get("/api/v1/clients/{cliente_id}")
async def get_client(
    cliente_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.get(
            f"{CLIENTS_SERVICE_URL}/clientes/{cliente_id}",
            headers=ctx.headers_for(CLIENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Clients Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando cliente")
    return {"client": upstream.json()}


@app.post("/api/v1/clients", status_code=201)
async def create_client(
    body: ClienteCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.post(
            f"{CLIENTS_SERVICE_URL}/clientes",
            json=body.model_dump(),
            headers=ctx.headers_for(CLIENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Clients Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible crear el cliente")
    return {"created": upstream.json()}


@app.put("/api/v1/clients/{cliente_id}")
async def update_client(
    cliente_id: str,
    body: ClienteUpdateRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.put(
            f"{CLIENTS_SERVICE_URL}/clientes/{cliente_id}",
            json=body.model_dump(exclude_none=True),
            headers=ctx.headers_for(CLIENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Clients Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible actualizar el cliente")
    return {"updated": upstream.json()}


@app.delete("/api/v1/clients/{cliente_id}")
async def delete_client(
    cliente_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.delete(
            f"{CLIENTS_SERVICE_URL}/clientes/{cliente_id}",
            headers=ctx.headers_for(CLIENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Clients Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible eliminar el cliente")
    return upstream.json()


# --------------------------------------------------------------------------
# PAYMENTS (/api/v1/payments)
# --------------------------------------------------------------------------
@app.get("/api/v1/payments")
async def list_payments(
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.get(
            f"{PAYMENTS_SERVICE_URL}/pagos",
            headers=ctx.headers_for(PAYMENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Payments Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando pagos")
    return {"payments": upstream.json()}


@app.get("/api/v1/payments/{pago_id}")
async def get_payment(
    pago_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.get(
            f"{PAYMENTS_SERVICE_URL}/pagos/{pago_id}",
            headers=ctx.headers_for(PAYMENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Payments Service no disponible") from exc

    _raise_for_upstream(upstream, "Error consultando pago")
    return {"payment": upstream.json()}


@app.post("/api/v1/payments", status_code=201)
async def crear_pago_gateway(
    body: CrearPagoRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(f"[API GATEWAY] Enrutando POST /pagos corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.post(
            f"{PAYMENTS_SERVICE_URL}/pagos",
            json={"pedido_id": body.pedido_id},
            headers=ctx.headers_for(PAYMENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Payments Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible registrar el pago")
    return {"payment": upstream.json()}


@app.put("/api/v1/payments/{pago_id}/confirm")
async def confirmar_pago_gateway(
    pago_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    print(
        f"[API GATEWAY] Enrutando PUT /pagos/{pago_id}/confirmar corr={ctx.correlation_id} "
        f"usuario='{ctx.username}'"
    )
    try:
        upstream = await request.app.state.http.put(
            f"{PAYMENTS_SERVICE_URL}/pagos/{pago_id}/confirmar",
            headers=ctx.headers_for(PAYMENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Payments Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible confirmar el pago")
    return {"payment": upstream.json()}


@app.delete("/api/v1/payments/{pago_id}")
async def delete_payment(
    pago_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    try:
        upstream = await request.app.state.http.delete(
            f"{PAYMENTS_SERVICE_URL}/pagos/{pago_id}",
            headers=ctx.headers_for(PAYMENTS_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Payments Service no disponible") from exc

    _raise_for_upstream(upstream, "No fue posible eliminar el pago")
    return upstream.json()


# --------------------------------------------------------------------------
# GRAPHQL (/graphql)
# --------------------------------------------------------------------------
@app.post("/graphql")
async def graphql_endpoint(
    body: GraphQLRequest,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
):
    if not GRAPHQL_INTERNAL_KEY:
        raise HTTPException(status_code=503, detail="GraphQL no esta configurado")

    print(f"[API GATEWAY] Enrutando POST /graphql corr={ctx.correlation_id} usuario='{ctx.username}'")
    try:
        upstream = await request.app.state.http.post(
            f"{GRAPHQL_SERVICE_URL}/graphql",
            json=body.model_dump(exclude_none=True),
            headers=ctx.headers_for(GRAPHQL_INTERNAL_KEY),
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="GraphQL Service no disponible") from exc

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json",
    )


FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")