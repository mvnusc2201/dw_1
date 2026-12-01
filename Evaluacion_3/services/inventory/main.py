import os

from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from pymongo import MongoClient

from services.common_security import (
    CallerContext,
    get_caller_context,
    require_roles,
    verify_internal_key_middleware,
)


app = FastAPI(
    title="Inventory Service",
    description="Microservicio privado de inventario y catalogo - Doggy's",
)

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="INVENTORY",
        env_var_name="INVENTORY_INTERNAL_KEY",
        protected_prefixes=("/productos",),
    )
)

client = MongoClient(os.getenv("MONGO_URL", "mongodb://mongodb:27017/"))
db = client["UNAB"]
productos_collection = db["productos"]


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


def serialize_producto(producto: dict) -> dict:
    return {
        "id": str(producto["_id"]),
        "nombre": producto.get("nombre"),
        "descripcion": producto.get("descripcion"),
        "precio": producto.get("precio"),
        "stock": producto.get("stock"),
        "disponible": producto.get("disponible"),
    }


@app.get("/health")
def health():
    return {"status": "OK", "service": "inventory"}


@app.get("/productos")
def obtener_productos(caller: CallerContext = Depends(get_caller_context)):
    productos = [serialize_producto(p) for p in productos_collection.find()]
    print(
        f"[PERSISTENCIA MONGODB] INVENTORY SELECT (find) corr={caller.correlation_id} "
        f"-> {len(productos)} productos"
    )
    return productos


@app.get("/productos/{producto_id}")
def obtener_producto(
    producto_id: str,
    caller: CallerContext = Depends(get_caller_context),
):
    if not ObjectId.is_valid(producto_id):
        raise HTTPException(status_code=400, detail="ID de producto invalido")

    producto = productos_collection.find_one({"_id": ObjectId(producto_id)})
    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    print(
        f"[PERSISTENCIA MONGODB] INVENTORY SELECT (find_one) corr={caller.correlation_id} "
        f"-> producto_id={producto_id}"
    )
    return serialize_producto(producto)


@app.post("/productos", status_code=201)
def crear_producto(
    body: ProductoCreate,
    caller: CallerContext = Depends(require_roles("INVENTORY", "admin")),
):
    nuevo_producto = body.model_dump()
    resultado = productos_collection.insert_one(nuevo_producto)
    producto_creado = productos_collection.find_one({"_id": resultado.inserted_id})

    print(
        f"[PERSISTENCIA MONGODB] INVENTORY INSERT corr={caller.correlation_id} "
        f"-> _id={resultado.inserted_id}, admin='{caller.username}'"
    )
    return serialize_producto(producto_creado)


@app.put("/productos/{producto_id}")
def actualizar_producto(
    producto_id: str,
    body: ProductoUpdate,
    caller: CallerContext = Depends(require_roles("INVENTORY", "admin")),
):
    if not ObjectId.is_valid(producto_id):
        raise HTTPException(status_code=400, detail="ID de producto invalido")

    cambios = body.model_dump(exclude_none=True)
    if not cambios:
        raise HTTPException(status_code=400, detail="No se enviaron campos para actualizar")

    resultado = productos_collection.update_one(
        {"_id": ObjectId(producto_id)},
        {"$set": cambios},
    )
    if resultado.matched_count == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    producto_actualizado = productos_collection.find_one({"_id": ObjectId(producto_id)})
    print(
        f"[PERSISTENCIA MONGODB] INVENTORY UPDATE corr={caller.correlation_id} "
        f"-> producto_id={producto_id}, campos={list(cambios.keys())}, admin='{caller.username}'"
    )
    return serialize_producto(producto_actualizado)


@app.delete("/productos/{producto_id}")
def eliminar_producto(
    producto_id: str,
    caller: CallerContext = Depends(require_roles("INVENTORY", "admin")),
):
    if not ObjectId.is_valid(producto_id):
        raise HTTPException(status_code=400, detail="ID de producto invalido")

    resultado = productos_collection.delete_one({"_id": ObjectId(producto_id)})
    if resultado.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    print(
        f"[PERSISTENCIA MONGODB] INVENTORY DELETE corr={caller.correlation_id} "
        f"-> producto_id={producto_id}, admin='{caller.username}'"
    )
    return {"message": "Producto eliminado correctamente", "id": producto_id}