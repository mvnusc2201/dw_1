import os
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from pymongo import MongoClient, ReturnDocument

from services.common_security import (
    CallerContext, get_caller_context, require_roles, verify_internal_key_middleware,
)

app = FastAPI(title="Inventory Service", description="Inventario privado de Doggy's")
app.middleware("http")(verify_internal_key_middleware(
    service_name="INVENTORY", env_var_name="INVENTORY_INTERNAL_KEY",
    protected_prefixes=("/productos",),
))
client = MongoClient(os.getenv("MONGO_URL", "mongodb://mongodb:27017/"), serverSelectionTimeoutMS=5000)
productos_collection = client["UNAB"]["productos"]

class ProductoCreate(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    descripcion: str | None = Field(default="", max_length=300)
    precio: int = Field(gt=0, le=500000)
    stock: int = Field(default=0, ge=0, le=100000)
    disponible: bool = True

class ProductoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=100)
    descripcion: str | None = Field(default=None, max_length=300)
    precio: int | None = Field(default=None, gt=0, le=500000)
    stock: int | None = Field(default=None, ge=0, le=100000)
    disponible: bool | None = None

class ReservaCreate(BaseModel):
    reserva_id: str = Field(pattern=r"^[0-9a-f]{24}$")
    cantidad: int = Field(ge=1, le=50)

def oid(valor: str) -> ObjectId:
    if not ObjectId.is_valid(valor):
        raise HTTPException(400, "ID de producto invalido")
    return ObjectId(valor)

def serialize_producto(producto: dict) -> dict:
    return {
        "id": str(producto["_id"]), "nombre": producto.get("nombre"),
        "descripcion": producto.get("descripcion"), "precio": producto.get("precio"),
        "stock": producto.get("stock", 0),
        "disponible": bool(producto.get("disponible") and producto.get("stock", 0) > 0),
    }

def solo_orders(caller: CallerContext = Depends(get_caller_context)) -> CallerContext:
    if caller.internal_service != "orders":
        raise HTTPException(403, "Operacion reservada a Orders Service")
    return caller

@app.get("/health")
def health():
    return {"status": "OK", "service": "inventory"}

@app.get("/productos")
def obtener_productos(caller: CallerContext = Depends(get_caller_context)):
    productos = [serialize_producto(p) for p in productos_collection.find()]
    print(f"[PERSISTENCIA MONGODB] INVENTORY SELECT corr={caller.correlation_id} encontrados={len(productos)}")
    return productos

@app.get("/productos/{producto_id}")
def obtener_producto(producto_id: str, caller: CallerContext = Depends(get_caller_context)):
    producto = productos_collection.find_one({"_id": oid(producto_id)})
    if not producto:
        raise HTTPException(404, "Producto no encontrado")
    print(f"[PERSISTENCIA MONGODB] INVENTORY SELECT corr={caller.correlation_id} producto_id={producto_id}")
    return serialize_producto(producto)

@app.post("/productos", status_code=201)
def crear_producto(body: ProductoCreate, caller: CallerContext = Depends(require_roles("INVENTORY", "admin"))):
    resultado = productos_collection.insert_one(body.model_dump())
    print(f"[PERSISTENCIA MONGODB] INVENTORY INSERT corr={caller.correlation_id} id={resultado.inserted_id}")
    return serialize_producto(productos_collection.find_one({"_id": resultado.inserted_id}))

@app.put("/productos/{producto_id}")
def actualizar_producto(producto_id: str, body: ProductoUpdate, caller: CallerContext = Depends(require_roles("INVENTORY", "admin"))):
    cambios = body.model_dump(exclude_none=True)
    if not cambios:
        raise HTTPException(400, "No se enviaron campos para actualizar")
    actualizado = productos_collection.find_one_and_update(
        {"_id": oid(producto_id)}, {"$set": cambios}, return_document=ReturnDocument.AFTER,
    )
    if actualizado is None:
        raise HTTPException(404, "Producto no encontrado")
    print(f"[PERSISTENCIA MONGODB] INVENTORY UPDATE corr={caller.correlation_id} producto_id={producto_id}")
    return serialize_producto(actualizado)

@app.delete("/productos/{producto_id}")
def eliminar_producto(producto_id: str, caller: CallerContext = Depends(require_roles("INVENTORY", "admin"))):
    ident = oid(producto_id)
    resultado = productos_collection.delete_one({"_id": ident, "reservas.0": {"$exists": False}})
    if resultado.deleted_count == 0:
        if productos_collection.find_one({"_id": ident}, {"_id": 1}):
            raise HTTPException(409, "Producto con reservas registradas")
        raise HTTPException(404, "Producto no encontrado")
    print(f"[PERSISTENCIA MONGODB] INVENTORY DELETE corr={caller.correlation_id} producto_id={producto_id}")
    return {"message": "Producto eliminado correctamente", "id": producto_id}


def respuesta_reserva(producto: dict, reserva: dict) -> dict:
    return {"reserva_id": reserva["id"], "cantidad": reserva["cantidad"],
            "precio": reserva["precio"], "nombre": reserva["nombre"],
            "stock_restante": producto.get("stock", 0)}

@app.post("/productos/{producto_id}/reservas", status_code=201)
def reservar_stock(producto_id: str, body: ReservaCreate, caller: CallerContext = Depends(solo_orders)):
    ident = oid(producto_id)
    producto = productos_collection.find_one_and_update(
        {"_id": ident, "disponible": True, "stock": {"$gte": body.cantidad},
         "reservas.id": {"$ne": body.reserva_id}},
        [{"$set": {"stock": {"$subtract": ["$stock", body.cantidad]},
                   "reservas": {"$concatArrays": [{"$ifNull": ["$reservas", []]}, [{
                       "id": body.reserva_id, "cantidad": body.cantidad, "precio": "$precio",
                       "nombre": "$nombre", "created_at": datetime.now(timezone.utc),
                   }]]}}}], return_document=ReturnDocument.AFTER,
    )
    if producto is None:
        producto = productos_collection.find_one({"_id": ident})
        if producto is None:
            raise HTTPException(404, "Producto no encontrado")
        reserva = next((r for r in producto.get("reservas", []) if r["id"] == body.reserva_id), None)
        if reserva:
            if reserva["cantidad"] != body.cantidad:
                raise HTTPException(409, "Reserva reutilizada con distinta cantidad")
            return respuesta_reserva(producto, reserva)
        raise HTTPException(409, "Stock insuficiente o producto no disponible")
    reserva = next(r for r in producto["reservas"] if r["id"] == body.reserva_id)
    print(f"[PERSISTENCIA MONGODB] INVENTORY RESERVA ATOMICA corr={caller.correlation_id} producto_id={producto_id} reserva_id={body.reserva_id} cantidad={body.cantidad} stock={producto['stock']}")
    return respuesta_reserva(producto, reserva)

@app.delete("/productos/{producto_id}/reservas/{reserva_id}")
def liberar_stock(producto_id: str, reserva_id: str, caller: CallerContext = Depends(solo_orders)):
    ident = oid(producto_id)
    if not ObjectId.is_valid(reserva_id):
        raise HTTPException(400, "ID de reserva invalido")
    previo = productos_collection.find_one({"_id": ident, "reservas.id": reserva_id}, {"reservas.$": 1})
    if previo is None:
        return {"reserva_id": reserva_id, "liberada": False}
    cantidad = previo["reservas"][0]["cantidad"]
    resultado = productos_collection.update_one(
        {"_id": ident, "reservas.id": reserva_id},
        {"$inc": {"stock": cantidad}, "$pull": {"reservas": {"id": reserva_id}}},
    )
    liberada = resultado.modified_count == 1
    print(f"[PERSISTENCIA MONGODB] INVENTORY COMPENSACION corr={caller.correlation_id} reserva_id={reserva_id} liberada={liberada}")
    return {"reserva_id": reserva_id, "liberada": liberada}
