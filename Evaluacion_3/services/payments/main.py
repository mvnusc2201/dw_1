import math
import os
from datetime import datetime, timezone

import httpx
from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

from services.common_security import (
    CallerContext,
    require_roles,
    verify_internal_key_middleware,
)


app = FastAPI(
    title="Payments Service",
    description="Microservicio privado de pagos - Doggy's",
)

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="PAYMENTS",
        env_var_name="PAYMENTS_INTERNAL_KEY",
        protected_prefixes=("/pagos",),
    )
)

MONGO_URL = os.getenv("MONGO_URL", "mongodb://mongodb:27017/")
ORDERS_URL = os.getenv("ORDERS_URL", "http://orders:9103")
ORDERS_INTERNAL_KEY = os.getenv("ORDERS_INTERNAL_KEY", "")

client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
db = client["UNAB"]
pagos_collection = db["pagos"]

pagos_collection.create_index("pedido_id", unique=True, name="uq_pago_pedido")


class PagoCreate(BaseModel):
    pedido_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")


def serialize_pago(pago: dict) -> dict:
    return {
        "id": str(pago["_id"]),
        "pedido_id": pago.get("pedido_id"),
        "cliente_id": pago.get("cliente_id"),
        "monto": pago.get("monto"),
        "estado": pago.get("estado"),
        "proveedor": pago.get("proveedor"),
        "created_at": pago.get("created_at"),
    }


def _orders_headers(caller: CallerContext) -> dict:
    return {
        "X-Internal-Key": ORDERS_INTERNAL_KEY,
        "X-Internal-Service": "payments",
        "X-Correlation-Id": caller.correlation_id,
    }


@app.get("/health")
def health():
    return {"status": "OK", "service": "payments"}


@app.get("/pagos")
def obtener_pagos(
    caller: CallerContext = Depends(
        require_roles("PAYMENTS", "cliente", "operador", "admin")
    ),
):
    filtro = {} if caller.is_staff else {"cliente_id": caller.user_id}
    pagos = [serialize_pago(p) for p in pagos_collection.find(filtro).sort("_id", -1)]

    print(
        f"[PERSISTENCIA MONGODB] PAYMENTS SELECT (find) corr={caller.correlation_id} "
        f"-> filtro={filtro}, encontrados={len(pagos)}"
    )
    return pagos


@app.get("/pagos/{pago_id}")
def obtener_pago(
    pago_id: str,
    caller: CallerContext = Depends(
        require_roles("PAYMENTS", "cliente", "operador", "admin")
    ),
):
    if not ObjectId.is_valid(pago_id):
        raise HTTPException(status_code=400, detail="ID de pago invalido")

    pago = pagos_collection.find_one({"_id": ObjectId(pago_id)})
    if pago is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    if not caller.is_staff and pago.get("cliente_id") != caller.user_id:
        print(
            f"[BACKEND PAYMENTS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' intento consultar pago ajeno {pago_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No tienes permiso para acceder a este pago",
        )

    print(
        f"[PERSISTENCIA MONGODB] PAYMENTS SELECT (find_one) corr={caller.correlation_id} "
        f"-> pago_id={pago_id}"
    )
    return serialize_pago(pago)


@app.post("/pagos", status_code=201)
async def crear_pago(
    body: PagoCreate,
    caller: CallerContext = Depends(require_roles("PAYMENTS", "cliente", "admin")),
):
    pedido_id = body.pedido_id

    try:
        async with httpx.AsyncClient(timeout=5.0) as http_client:
            response = await http_client.get(
                f"{ORDERS_URL}/pedidos/{pedido_id}",
                headers=_orders_headers(caller),
            )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Orders Service no disponible") from exc

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Error consultando el pedido")

    pedido = response.json()
    if pedido.get("id") != pedido_id:
        raise HTTPException(status_code=502, detail="Identificador de pedido inconsistente")

    if not caller.is_admin and pedido.get("cliente_id") != caller.user_id:
        print(
            f"[BACKEND PAYMENTS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' intento pagar pedido ajeno {pedido_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No puedes registrar un pago para un pedido ajeno",
        )

    monto = pedido.get("total")
    if isinstance(monto, bool) or not isinstance(monto, (int, float)) or not math.isfinite(monto) or monto <= 0:
        raise HTTPException(status_code=409, detail="El pedido no tiene un monto valido")

    if pedido.get("estado") == "pagado":
        raise HTTPException(status_code=409, detail="El pedido ya esta pagado")

    nuevo_pago = {
        "pedido_id": pedido_id,
        "cliente_id": pedido.get("cliente_id"),
        "monto": monto,
        "estado": "pendiente",
        "proveedor": "simulado",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        resultado = pagos_collection.insert_one(nuevo_pago)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=409,
            detail="Este pedido ya tiene un pago registrado",
        ) from exc

    pago_creado = pagos_collection.find_one({"_id": resultado.inserted_id})
    print(
        f"[PERSISTENCIA MONGODB] PAYMENTS INSERT corr={caller.correlation_id} "
        f"-> _id={resultado.inserted_id}, pedido_id={pedido_id}, monto={monto}"
    )
    return serialize_pago(pago_creado)


@app.put("/pagos/{pago_id}/confirmar")
async def confirmar_pago(
    pago_id: str,
    caller: CallerContext = Depends(
        require_roles("PAYMENTS", "cliente", "operador", "admin")
    ),
):
    if not ObjectId.is_valid(pago_id):
        raise HTTPException(status_code=400, detail="ID de pago invalido")

    pago_object_id = ObjectId(pago_id)
    pago = pagos_collection.find_one({"_id": pago_object_id})
    if pago is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    if not caller.is_staff and pago.get("cliente_id") != caller.user_id:
        print(
            f"[BACKEND PAYMENTS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' intento confirmar pago ajeno {pago_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No tienes permiso para confirmar este pago",
        )

    if pago.get("estado") == "pagado":
        raise HTTPException(status_code=409, detail="El pago ya fue confirmado")

    pago_bloqueado = pagos_collection.find_one_and_update(
        {"_id": pago_object_id, "estado": "pendiente"},
        {"$set": {"estado": "confirmando"}},
        return_document=ReturnDocument.AFTER,
    )
    if pago_bloqueado is None:
        raise HTTPException(
            status_code=409,
            detail="El pago no esta pendiente o ya se esta confirmando",
        )

    pedido_id = pago_bloqueado["pedido_id"]

    try:
        async with httpx.AsyncClient(timeout=5.0) as http_client:
            response = await http_client.put(
                f"{ORDERS_URL}/pedidos/{pedido_id}/estado",
                json={"estado": "pagado"},
                headers=_orders_headers(caller),
            )
        if response.status_code not in (200, 204):
            raise HTTPException(status_code=502, detail="Orders Service rechazo la actualizacion")
    except (httpx.RequestError, HTTPException) as exc:
        pagos_collection.update_one(
            {"_id": pago_object_id, "estado": "confirmando"},
            {"$set": {"estado": "pendiente"}},
        )
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=503, detail="No fue posible actualizar el pedido") from exc

    pagos_collection.update_one(
        {"_id": pago_object_id, "estado": "confirmando"},
        {"$set": {"estado": "pagado"}},
    )
    pago_actualizado = pagos_collection.find_one({"_id": pago_object_id})
    print(
        f"[PERSISTENCIA MONGODB] PAYMENTS UPDATE corr={caller.correlation_id} "
        f"-> pago_id={pago_id}, estado='pagado'"
    )
    return serialize_pago(pago_actualizado)


@app.delete("/pagos/{pago_id}")
def eliminar_pago(
    pago_id: str,
    caller: CallerContext = Depends(require_roles("PAYMENTS", "admin")),
):
    if not ObjectId.is_valid(pago_id):
        raise HTTPException(status_code=400, detail="ID de pago invalido")

    pago = pagos_collection.find_one({"_id": ObjectId(pago_id)})
    if pago is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado")

    if pago.get("estado") == "pagado":
        raise HTTPException(status_code=409, detail="No se puede eliminar un pago ya confirmado")

    pagos_collection.delete_one({"_id": ObjectId(pago_id)})
    print(
        f"[PERSISTENCIA MONGODB] PAYMENTS DELETE corr={caller.correlation_id} "
        f"-> pago_id={pago_id}, admin='{caller.username}'"
    )
    return {"message": "Pago pendiente eliminado correctamente", "id": pago_id}