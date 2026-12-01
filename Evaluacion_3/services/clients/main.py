import os

from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from services.common_security import (
    CallerContext,
    require_roles,
    verify_internal_key_middleware,
)


app = FastAPI(
    title="Clients Service",
    description="Microservicio privado de clientes - Doggy's",
)

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="CLIENTS",
        env_var_name="CLIENTS_INTERNAL_KEY",
        protected_prefixes=("/clientes",),
    )
)

client = MongoClient(
    os.getenv("MONGO_URL") or os.getenv("MONGO_URI") or "mongodb://mongodb:27017/"
)
db = client["UNAB"]
clientes_collection = db["clientes"]


class InternalClientRegister(BaseModel):
    user_id: str = Field(pattern=r"^CLI-[A-Za-z0-9-]+$", max_length=70)
    nombre: str = Field(min_length=2, max_length=80)
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefono: str = Field(pattern=r"^\+569\d{8}$")


class ClienteCreate(BaseModel):
    user_id: str = Field(min_length=3, max_length=70)
    nombre: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefono: str = Field(pattern=r"^\+569\d{8}$")
    direccion: str | None = Field(default=None, max_length=200)


class ClienteUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    telefono: str | None = Field(default=None, pattern=r"^\+569\d{8}$")
    direccion: str | None = Field(default=None, max_length=200)


def serialize_cliente(cliente: dict) -> dict:
    return {
        "id": str(cliente["_id"]),
        "user_id": cliente.get("user_id"),
        "nombre": cliente.get("nombre"),
        "email": cliente.get("email"),
        "telefono": cliente.get("telefono"),
        "direccion": cliente.get("direccion"),
    }


def _buscar_cliente(cliente_id: str) -> dict | None:
    if ObjectId.is_valid(cliente_id):
        encontrado = clientes_collection.find_one({"_id": ObjectId(cliente_id)})
        if encontrado:
            return encontrado
    return clientes_collection.find_one({"user_id": cliente_id})


@app.get("/health")
def health():
    return {"status": "OK", "service": "clients"}


@app.post("/clientes/internal/register", status_code=201)
def registrar_perfil_interno(
    body: InternalClientRegister,
    response: Response,
):
    nuevo_cliente = {
        "user_id": body.user_id,
        "nombre": body.nombre.strip(),
        "email": body.correo.strip().lower(),
        "telefono": body.telefono,
        "direccion": None,
    }
    creado = False
    try:
        resultado = clientes_collection.update_one(
            {"user_id": body.user_id},
            {"$setOnInsert": nuevo_cliente},
            upsert=True,
        )
        creado = resultado.upserted_id is not None
    except DuplicateKeyError:
        pass

    perfil = clientes_collection.find_one({"user_id": body.user_id})
    if perfil is None:
        raise HTTPException(status_code=503, detail="No fue posible recuperar el perfil")

    response.status_code = 201 if creado else 200
    print(f"[PERSISTENCIA MONGODB] CLIENTS UPSERT interno -> user_id={body.user_id}")
    return serialize_cliente(perfil)


@app.get("/clientes")
def obtener_clientes(
    caller: CallerContext = Depends(
        require_roles(
            "CLIENTS",
            "cliente",
            "operador",
            "admin",
            allow_internal_services=("graphql_gateway",),
        )
    ),
):
    filtro = {} if caller.is_staff else {"user_id": caller.user_id}
    clientes = [serialize_cliente(c) for c in clientes_collection.find(filtro)]
    print(
        f"[PERSISTENCIA MONGODB] CLIENTS SELECT (find) corr={caller.correlation_id} "
        f"-> filtro={filtro}, encontrados={len(clientes)}"
    )
    return clientes


@app.get("/clientes/{cliente_id}")
def obtener_cliente(
    cliente_id: str,
    caller: CallerContext = Depends(
        require_roles(
            "CLIENTS",
            "cliente",
            "operador",
            "admin",
            allow_internal_services=("graphql_gateway",),
        )
    ),
):
    cliente = _buscar_cliente(cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    if not caller.is_staff and cliente.get("user_id") != caller.user_id:
        print(
            f"[BACKEND CLIENTS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' intento consultar perfil ajeno {cliente_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No tienes permiso para acceder a este perfil",
        )

    print(
        f"[PERSISTENCIA MONGODB] CLIENTS SELECT (find_one) corr={caller.correlation_id} "
        f"-> cliente_id={cliente_id}"
    )
    return serialize_cliente(cliente)


@app.post("/clientes", status_code=201)
def crear_cliente(
    body: ClienteCreate,
    caller: CallerContext = Depends(require_roles("CLIENTS", "admin")),
):
    nuevo_cliente = {
        "user_id": body.user_id,
        "nombre": body.nombre.strip(),
        "email": body.email.strip().lower(),
        "telefono": body.telefono,
        "direccion": body.direccion,
    }
    resultado = clientes_collection.insert_one(nuevo_cliente)
    cliente_creado = clientes_collection.find_one({"_id": resultado.inserted_id})

    print(
        f"[PERSISTENCIA MONGODB] CLIENTS INSERT corr={caller.correlation_id} "
        f"-> _id={resultado.inserted_id}, admin='{caller.username}'"
    )
    return serialize_cliente(cliente_creado)


@app.put("/clientes/{cliente_id}")
def actualizar_cliente(
    cliente_id: str,
    body: ClienteUpdate,
    caller: CallerContext = Depends(require_roles("CLIENTS", "cliente", "admin")),
):
    cliente = _buscar_cliente(cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    if not caller.is_admin and cliente.get("user_id") != caller.user_id:
        print(
            f"[BACKEND CLIENTS] DENEGADO (403) corr={caller.correlation_id}: "
            f"usuario='{caller.username}' intento modificar perfil ajeno {cliente_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="No tienes permiso para modificar este perfil",
        )

    cambios = body.model_dump(exclude_none=True)
    if not cambios:
        raise HTTPException(status_code=400, detail="No se enviaron campos para actualizar")

    clientes_collection.update_one({"_id": cliente["_id"]}, {"$set": cambios})
    cliente_actualizado = clientes_collection.find_one({"_id": cliente["_id"]})

    print(
        f"[PERSISTENCIA MONGODB] CLIENTS UPDATE corr={caller.correlation_id} "
        f"-> _id={cliente['_id']}, campos={list(cambios.keys())}"
    )
    return serialize_cliente(cliente_actualizado)


@app.delete("/clientes/{cliente_id}")
def eliminar_cliente(
    cliente_id: str,
    caller: CallerContext = Depends(require_roles("CLIENTS", "admin")),
):
    cliente = _buscar_cliente(cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    clientes_collection.delete_one({"_id": cliente["_id"]})
    print(
        f"[PERSISTENCIA MONGODB] CLIENTS DELETE corr={caller.correlation_id} "
        f"-> _id={cliente['_id']}, admin='{caller.username}'"
    )
    return {"message": "Cliente eliminado correctamente", "id": str(cliente["_id"])}