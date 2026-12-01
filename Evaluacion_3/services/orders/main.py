import os
from datetime import datetime, timezone

import httpx
from bson import ObjectId
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from services.common_security import (
    CallerContext,
    require_roles,
    verify_internal_key_middleware,
)


app = FastAPI(
    title="Orders Service",
    description="Microservicio privado de pedidos - Doggy's",
)

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="ORDERS",
        env_var_name="ORDERS_INTERNAL_KEY",
        protected_prefixes=("/pedidos",),
    )
)

client = MongoClient(os.getenv("MONGO_URL", "mongodb://mongodb:27017/"))
db = client["UNAB"]
pedidos_collection = db["pedidos"]

try:
    pedidos_collection.drop_index("uq_pedido_idempotency")
except Exception:
    pass

pedidos_collection.create_index(
    [("cliente_id", 1), ("idempotency_key", 1)],
    unique=True,
    partialFilterExpression={"idempotency_key": {"$type": "string"}},
    name="uq_pedido_idempotency",
)

INVENTORY_URL = os.getenv("INVENTORY_URL", "http://inventory:9102")
INVENTORY_INTERNAL_KEY = os.getenv("INVENTORY_INTERNAL_KEY", "")

ESTADOS_VALIDOS = {
    "pendiente",
    "pagado",
    "preparando",
    "enviado",
    "entregado",
    "cancelado",
}


class PedidoCreate(BaseModel):
    producto_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")
    cantidad: int = Field(ge=1, le=50)
    cliente_id: str | None = None


class EstadoUpdate(BaseModel):
    estado: str


def serialize_pedido(pedido: dict) -> dict:
    return {
        "id": str(pedido["_id"]),
        "cliente_id": pedido.get("cliente_id"),
        "producto_id": pedido.get("producto_id"),
        "producto_nombre": pedido.get("producto_nombre"),
        "precio_unitario": pedido.get("precio_unitario"),
        "cantidad": pedido.get("cantidad"),
        "estado": pedido.get("estado"),
        "total": pedido.get("total"),
        "created_at": pedido.get("created_at"),
    }


@app.get("/health")
def health():
    return {"status": "OK", "service": "orders"}


@app.get("/pedidos")
def obtener_pedidos(
    caller: CallerContext = Depends(
        require_roles(
            "ORDERS",
            "cliente",
            "operador",
            "admin",
            allow_internal_services=("graphql_gateway",),
        )
    ),
):
    filtro = {} if caller.is_staff else {"cliente_id": caller.user_id}
    pedidos = [serialize_pedido(p) for p in pedidos_collection.find(filtro).sort("_id", -1)]

    print(
        f"[PERSISTENCIA MONGODB] ORDERS SELECT (find) corr={caller.correlation_id} "
        f"-> filtro={filtro}, encontrados={len(pedidos)}"
    )
    return pedidos


@app.get("/pedidos/{pedido_id}")
def obtener_pedido(
    pedido_id: str,
    caller: CallerContext = Depends(
        require_roles(
            "ORDERS",
            "cliente",
            "operador",
            "admin",
            allow_internal_services=("payments", "graphql_gateway"),
        )
    ),
):
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(status_code=400, detail="ID de pedido invalido")

    pedido = pedidos_collection.find_one({"_id": ObjectId(pedido_id)})
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if (
        not caller.is_staff
        and caller.internal_service != "payments"
        and pedido.get("cliente_id") != caller.user_id
    ):
        print(
            f"[BACKEND ORDERS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' ({caller.user_id}) intento consultar pedido ajeno {pedido_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No tienes permiso para acceder a este pedido",
        )

    print(
        f"[PERSISTENCIA MONGODB] ORDERS SELECT (find_one) corr={caller.correlation_id} "
        f"-> pedido_id={pedido_id}"
    )
    return serialize_pedido(pedido)


@app.post("/pedidos", status_code=201)
async def crear_pedido(
    body: PedidoCreate,
    response: Response,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
    caller: CallerContext = Depends(require_roles("ORDERS", "cliente", "admin")),
):
    cliente_id = body.cliente_id if (caller.is_admin and body.cliente_id) else caller.user_id
    if not cliente_id:
        raise HTTPException(status_code=400, detail="cliente_id no disponible en la sesion")

    if x_idempotency_key:
        existente = pedidos_collection.find_one(
            {"cliente_id": cliente_id, "idempotency_key": x_idempotency_key}
        )
        if existente:
            print(
                f"[BACKEND ORDERS] IDEMPOTENCIA corr={caller.correlation_id}: "
                f"reutilizando pedido_id={existente['_id']} para key='{x_idempotency_key}'"
            )
            response.status_code = 200
            return serialize_pedido(existente)

    inv_headers = {
        "X-Internal-Key": INVENTORY_INTERNAL_KEY,
        "X-Internal-Service": "orders",
        "X-Correlation-Id": caller.correlation_id,
    }
    try:
        print(
            f"[BACKEND ORDERS] Consultando Inventory corr={caller.correlation_id} "
            f"-> GET {INVENTORY_URL}/productos/{body.producto_id}"
        )
        async with httpx.AsyncClient(timeout=5.0) as http_client:
            inv_resp = await http_client.get(
                f"{INVENTORY_URL}/productos/{body.producto_id}",
                headers=inv_headers,
            )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Inventory Service no disponible") from exc

    if inv_resp.status_code == 404:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    if inv_resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Error consultando inventario")

    producto = inv_resp.json()
    if not producto.get("disponible"):
        raise HTTPException(status_code=409, detail="Producto no disponible")

    stock = producto.get("stock", 0)
    if stock < body.cantidad:
        raise HTTPException(status_code=409, detail="Stock insuficiente")

    precio_oficial = producto.get("precio", 0)
    total = precio_oficial * body.cantidad

    nuevo_pedido = {
        "cliente_id": cliente_id,
        "producto_id": body.producto_id,
        "producto_nombre": producto.get("nombre"),
        "precio_unitario": precio_oficial,
        "cantidad": body.cantidad,
        "estado": "pendiente",
        "total": total,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if x_idempotency_key:
        nuevo_pedido["idempotency_key"] = x_idempotency_key

    try:
        resultado = pedidos_collection.insert_one(nuevo_pedido)
    except DuplicateKeyError:
        existente = pedidos_collection.find_one(
            {"cliente_id": cliente_id, "idempotency_key": x_idempotency_key}
        )
        if existente:
            response.status_code = 200
            return serialize_pedido(existente)
        raise HTTPException(status_code=409, detail="Pedido duplicado")

    pedido_creado = pedidos_collection.find_one({"_id": resultado.inserted_id})
    print(
        f"[PERSISTENCIA MONGODB] ORDERS INSERT corr={caller.correlation_id} "
        f"-> _id={resultado.inserted_id}, cliente_id={cliente_id}, total={total}"
    )
    return serialize_pedido(pedido_creado)


@app.put("/pedidos/{pedido_id}/estado")
def actualizar_estado(
    pedido_id: str,
    body: EstadoUpdate,
    caller: CallerContext = Depends(
        require_roles(
            "ORDERS",
            "operador",
            "admin",
            allow_internal_services=("payments",),
        )
    ),
):
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(status_code=400, detail="ID de pedido invalido")

    if body.estado not in ESTADOS_VALIDOS:
        raise HTTPException(status_code=400, detail="Estado invalido")

    resultado = pedidos_collection.update_one(
        {"_id": ObjectId(pedido_id)},
        {"$set": {"estado": body.estado}},
    )
    if resultado.matched_count == 0:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    pedido_actualizado = pedidos_collection.find_one({"_id": ObjectId(pedido_id)})
    print(
        f"[PERSISTENCIA MONGODB] ORDERS UPDATE corr={caller.correlation_id} "
        f"-> pedido_id={pedido_id}, estado='{body.estado}'"
    )
    return serialize_pedido(pedido_actualizado)


@app.delete("/pedidos/{pedido_id}")
def eliminar_pedido(
    pedido_id: str,
    caller: CallerContext = Depends(require_roles("ORDERS", "admin")),
):
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(status_code=400, detail="ID de pedido invalido")

    resultado = pedidos_collection.delete_one({"_id": ObjectId(pedido_id)})
    if resultado.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    print(
        f"[PERSISTENCIA MONGODB] ORDERS DELETE corr={caller.correlation_id} "
        f"-> pedido_id={pedido_id}, admin='{caller.username}'"
    )
    return {"message": "Pedido eliminado correctamente", "id": pedido_id}