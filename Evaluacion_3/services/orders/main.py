import os
from datetime import datetime, timezone

import httpx
from bson import ObjectId
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

from services.common_security import CallerContext, require_roles, verify_internal_key_middleware

app = FastAPI(title="Orders Service", description="Microservicio privado de pedidos - Doggy's")
app.middleware("http")(verify_internal_key_middleware(
    service_name="ORDERS", env_var_name="ORDERS_INTERNAL_KEY", protected_prefixes=("/pedidos",),
))
client = MongoClient(os.getenv("MONGO_URL", "mongodb://mongodb:27017/"), serverSelectionTimeoutMS=5000)
pedidos_collection = client["UNAB"]["pedidos"]
pedidos_collection.create_index(
    [("cliente_id", 1), ("idempotency_key", 1)], unique=True,
    partialFilterExpression={"idempotency_key": {"$type": "string"}}, name="uq_pedido_idempotency",
)
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://inventory:9102")
INVENTORY_INTERNAL_KEY = os.getenv("INVENTORY_INTERNAL_KEY", "")
ESTADOS_VALIDOS = {"pendiente", "pagado", "preparando", "enviado", "entregado", "cancelado"}

class PedidoCreate(BaseModel):
    producto_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")
    cantidad: int = Field(ge=1, le=50)
    cliente_id: str | None = None

class EstadoUpdate(BaseModel):
    estado: str

def oid(valor: str) -> ObjectId:
    if not ObjectId.is_valid(valor):
        raise HTTPException(400, "ID de pedido invalido")
    return ObjectId(valor)

def serialize_pedido(pedido: dict) -> dict:
    return {"id": str(pedido["_id"]), **{k: pedido.get(k) for k in (
        "cliente_id", "producto_id", "producto_nombre", "precio_unitario", "cantidad", "estado", "total", "created_at",
    )}}

def inv_headers(caller: CallerContext) -> dict:
    return {"X-Internal-Key": INVENTORY_INTERNAL_KEY, "X-Internal-Service": "orders", "X-Correlation-Id": caller.correlation_id}

def mismo_pedido(existente: dict, body: PedidoCreate):
    if existente.get("producto_id") != body.producto_id or existente.get("cantidad") != body.cantidad:
        raise HTTPException(409, "Clave de idempotencia reutilizada con datos diferentes")

async def compensar(producto_id: str, reserva_id: str, caller: CallerContext) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5.0) as http:
            resp = await http.delete(f"{INVENTORY_URL}/productos/{producto_id}/reservas/{reserva_id}", headers=inv_headers(caller))
            resp.raise_for_status()
        return True
    except httpx.HTTPError:
        print(f"[BACKEND ORDERS] COMPENSACION PENDIENTE corr={caller.correlation_id} producto_id={producto_id} reserva_id={reserva_id}")
        return False

@app.get("/health")
def health():
    return {"status": "OK", "service": "orders"}

@app.get("/pedidos")
def obtener_pedidos(caller: CallerContext = Depends(require_roles("ORDERS", "cliente", "operador", "admin", allow_internal_services=("graphql_gateway",)))):
    filtro = {} if caller.is_staff else {"cliente_id": caller.user_id}
    pedidos = [serialize_pedido(p) for p in pedidos_collection.find(filtro).sort("_id", -1)]
    print(f"[PERSISTENCIA MONGODB] ORDERS SELECT corr={caller.correlation_id} encontrados={len(pedidos)}")
    return pedidos

@app.get("/pedidos/{pedido_id}")
def obtener_pedido(pedido_id: str, caller: CallerContext = Depends(require_roles("ORDERS", "cliente", "operador", "admin", allow_internal_services=("payments", "graphql_gateway")))):
    pedido = pedidos_collection.find_one({"_id": oid(pedido_id)})
    if not pedido:
        raise HTTPException(404, "Pedido no encontrado")
    if not caller.is_staff and caller.internal_service != "payments" and pedido.get("cliente_id") != caller.user_id:
        print(f"[BACKEND ORDERS] DENEGADO (403) corr={caller.correlation_id} pedido_id={pedido_id}")
        raise HTTPException(403, "No tienes permiso para acceder a este pedido")
    print(f"[PERSISTENCIA MONGODB] ORDERS SELECT corr={caller.correlation_id} pedido_id={pedido_id}")
    return serialize_pedido(pedido)

@app.post("/pedidos", status_code=201)
async def crear_pedido(body: PedidoCreate, response: Response,
                       x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key", min_length=1, max_length=128),
                       caller: CallerContext = Depends(require_roles("ORDERS", "cliente", "admin"))):
    cliente_id = body.cliente_id if (caller.is_admin and body.cliente_id) else caller.user_id
    if not cliente_id:
        raise HTTPException(400, "cliente_id no disponible en la sesion")
    filtro = {"cliente_id": cliente_id, "idempotency_key": x_idempotency_key}
    if x_idempotency_key:
        existente = pedidos_collection.find_one(filtro)
        if existente:
            mismo_pedido(existente, body)
            response.status_code = 200
            print(f"[BACKEND ORDERS] IDEMPOTENCIA corr={caller.correlation_id} pedido_id={existente['_id']}")
            return serialize_pedido(existente)

    pedido_id = ObjectId()
    reserva_id = str(pedido_id)
    url = f"{INVENTORY_URL}/productos/{body.producto_id}/reservas"
    reserva = None
    for intento in range(2):
        try:
            async with httpx.AsyncClient(timeout=4.0) as http:
                reserva = await http.post(url, json={"reserva_id": reserva_id, "cantidad": body.cantidad}, headers=inv_headers(caller))
            break
        except httpx.RequestError:
            if intento == 1:
                print(f"[BACKEND ORDERS] RESERVA INCIERTA corr={caller.correlation_id} producto_id={body.producto_id} reserva_id={reserva_id}")
                raise HTTPException(503, "Inventory no disponible; reserva requiere verificacion")
    if reserva.status_code in (404, 409):
        raise HTTPException(reserva.status_code, reserva.json().get("detail", "Reserva rechazada"))
    if reserva.status_code != 201:
        print(f"[BACKEND ORDERS] RESERVA NO CONFIRMADA corr={caller.correlation_id} reserva_id={reserva_id} HTTP={reserva.status_code}")
        raise HTTPException(502, "No se pudo confirmar la reserva")

    producto = reserva.json()
    precio = producto["precio"]
    nuevo = {"_id": pedido_id, "cliente_id": cliente_id, "producto_id": body.producto_id,
             "producto_nombre": producto["nombre"], "precio_unitario": precio,
             "cantidad": body.cantidad, "estado": "pendiente", "total": precio * body.cantidad,
             "reserva_id": reserva_id, "created_at": datetime.now(timezone.utc).isoformat()}
    if x_idempotency_key:
        nuevo["idempotency_key"] = x_idempotency_key
    try:
        pedidos_collection.insert_one(nuevo)
    except DuplicateKeyError:
        if not await compensar(body.producto_id, reserva_id, caller):
            raise HTTPException(503, "Compensacion pendiente de verificacion")
        existente = pedidos_collection.find_one(filtro) if x_idempotency_key else None
        if existente:
            mismo_pedido(existente, body)
            response.status_code = 200
            return serialize_pedido(existente)
        raise HTTPException(409, "Pedido duplicado")
    except PyMongoError:
        print(f"[BACKEND ORDERS] ESCRITURA INCIERTA corr={caller.correlation_id} pedido_id={pedido_id} producto_id={body.producto_id}")
        raise HTTPException(503, "No se pudo confirmar la escritura; revisar el pedido antes de reintentar")
    print(f"[PERSISTENCIA MONGODB] ORDERS INSERT corr={caller.correlation_id} pedido_id={pedido_id} reserva_id={reserva_id} total={nuevo['total']}")
    return serialize_pedido(nuevo)

@app.put("/pedidos/{pedido_id}/estado")
def actualizar_estado(pedido_id: str, body: EstadoUpdate, caller: CallerContext = Depends(require_roles("ORDERS", "operador", "admin", allow_internal_services=("payments",)))):
    if body.estado not in ESTADOS_VALIDOS:
        raise HTTPException(400, "Estado invalido")
    if caller.internal_service == "payments" and body.estado != "pagado":
        raise HTTPException(403, "Payments solo puede confirmar estado pagado")
    resultado = pedidos_collection.update_one({"_id": oid(pedido_id)}, {"$set": {"estado": body.estado}})
    if not resultado.matched_count:
        raise HTTPException(404, "Pedido no encontrado")
    print(f"[PERSISTENCIA MONGODB] ORDERS UPDATE corr={caller.correlation_id} pedido_id={pedido_id} estado={body.estado}")
    return serialize_pedido(pedidos_collection.find_one({"_id": oid(pedido_id)}))

@app.delete("/pedidos/{pedido_id}")
def eliminar_pedido(pedido_id: str, caller: CallerContext = Depends(require_roles("ORDERS", "admin"))):
    resultado = pedidos_collection.delete_one({"_id": oid(pedido_id)})
    if not resultado.deleted_count:
        raise HTTPException(404, "Pedido no encontrado")
    print(f"[PERSISTENCIA MONGODB] ORDERS DELETE corr={caller.correlation_id} pedido_id={pedido_id}")
    return {"message": "Pedido eliminado correctamente", "id": pedido_id}
