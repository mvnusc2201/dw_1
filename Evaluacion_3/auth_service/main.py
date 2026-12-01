import hashlib
import hmac
import os
import secrets
import time
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from pymongo.errors import DuplicateKeyError, PyMongoError

from auth_service.clients_client import ClientsServiceError, crear_perfil_cliente
from auth_service.database import get_users_collection
from auth_service.security import hash_password, verify_password
from services.common_security import verify_internal_key_middleware


COOKIE_NAME = "session_token"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "1800"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

ALLOWED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]


def _hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)


def _make_user(user_id: str, password: str, roles: list[str]) -> dict:
    salt = os.urandom(16)
    return {
        "user_id": user_id,
        "salt": salt,
        "hash": _hash_password(password, salt),
        "roles": roles,
    }


# Cuentas ficticias por rol para entorno reproducible (Evaluacion 3)
USERS_DB: dict[str, dict] = {
    "cliente": _make_user("CLI-0001", "cliente123", ["cliente"]),
    "cliente2": _make_user("CLI-0002", "cliente123", ["cliente"]),
    "operador": _make_user("EMP-0001", "operador123", ["operador"]),
    "admin": _make_user("ADM-0001", "admin123", ["admin"]),
}

SESSIONS: dict[str, dict] = {}


class LoginRequest(BaseModel):
    username: str = Field(validation_alias=AliasChoices("username", "usuario"))
    password: str = Field(
        validation_alias=AliasChoices("password", "contrasena", "clave")
    )


class IntrospectRequest(BaseModel):
    token: str | None = None


class IntrospectResponse(BaseModel):
    active: bool
    user_id: str | None = None
    username: str | None = None
    roles: list[str] = Field(default_factory=list)
    exp: int | None = None


class RegisterRequest(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    correo: str = Field(
        min_length=5,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    telefono: str = Field(pattern=r"^\+569\d{8}$")
    clave: str = Field(min_length=8, max_length=72)
    aceptaTerminos: Literal[True]


def _authenticate(username: str, password: str) -> dict | None:
    username = username.strip().lower()

    demo_user = USERS_DB.get(username)
    if demo_user is not None:
        candidate = _hash_password(password, demo_user["salt"])
        if not hmac.compare_digest(candidate, demo_user["hash"]):
            return None
        return {
            "user_id": demo_user["user_id"],
            "username": username,
            "roles": demo_user["roles"],
        }

    try:
        user = get_users_collection().find_one({"correo": username})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503,
            detail="Servicio de identidades no disponible",
        ) from exc

    if user is None or not verify_password(password, user.get("password_hash", "")):
        return None

    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "roles": user["roles"],
    }


def _get_valid_session(token: str | None) -> dict | None:
    if not token:
        return None
    session = SESSIONS.get(token)
    if session is None:
        return None
    if session["exp"] <= time.time():
        SESSIONS.pop(token, None)
        return None
    return session


app = FastAPI(title="Doggis - Auth Service", version="2.0.0")

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="AUTH",
        env_var_name="AUTH_INTERNAL_KEY",
        protected_prefixes=("/auth",),
    )
)


@app.exception_handler(RequestValidationError)
async def manejar_error_validacion(request: Request, exc: RequestValidationError):
    errores_seguros = [
        {
            "type": error.get("type", "value_error"),
            "loc": list(error.get("loc", [])),
            "msg": error.get("msg", "Datos invalidos"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errores_seguros})


app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health():
    return {"service": "auth", "status": "ok"}


MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 900
LOGIN_FAILURES: dict[tuple[str, str], deque] = {}
LOGIN_FAILURES_LOCK = Lock()


def _login_key(username: str, request: Request) -> tuple[str, str]:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    ip = forwarded or (request.client.host if request.client else "unknown")
    return (username.strip().lower(), ip)


def _clean_attempts(attempts: deque, now: float) -> None:
    while attempts and now - attempts[0] >= LOGIN_WINDOW_SECONDS:
        attempts.popleft()


def _check_login_limit(key: tuple[str, str]) -> None:
    now = time.monotonic()
    with LOGIN_FAILURES_LOCK:
        attempts = LOGIN_FAILURES.get(key)
        if attempts is None:
            return
        _clean_attempts(attempts, now)
        if not attempts:
            del LOGIN_FAILURES[key]
            return
        if len(attempts) >= MAX_LOGIN_ATTEMPTS:
            retry_after = max(1, int(LOGIN_WINDOW_SECONDS - (now - attempts[0])) + 1)
            raise HTTPException(
                status_code=429,
                detail="Demasiados intentos. Intenta nuevamente mas tarde.",
                headers={"Retry-After": str(retry_after)},
            )


def _record_failed_login(key: tuple[str, str]) -> None:
    now = time.monotonic()
    with LOGIN_FAILURES_LOCK:
        attempts = LOGIN_FAILURES.setdefault(key, deque())
        _clean_attempts(attempts, now)
        attempts.append(now)


def _clear_login_failures(key: tuple[str, str]) -> None:
    with LOGIN_FAILURES_LOCK:
        LOGIN_FAILURES.pop(key, None)


@app.post("/auth/login")
def login(body: LoginRequest, response: Response, request: Request):
    corr_id = request.headers.get("X-Correlation-Id", "sin-corr-id")
    key = _login_key(body.username, request)
    _check_login_limit(key)

    user = _authenticate(body.username, body.password)
    if user is None:
        _record_failed_login(key)
        print(f"[AUTH SERVICE] Login FALLIDO (401) corr={corr_id} usuario='{body.username.strip().lower()}'")
        raise HTTPException(status_code=401, detail="Credenciales invalidas")

    _clear_login_failures(key)
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = {
        "user_id": user["user_id"],
        "username": user["username"],
        "roles": user["roles"],
        "exp": time.time() + SESSION_TTL_SECONDS,
    }

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    print(f"[AUTH SERVICE] Login APROBADO corr={corr_id} usuario='{user['username']}' roles={user['roles']}")
    return {
        "message": "Login exitoso",
        "user_id": user["user_id"],
        "username": user["username"],
        "roles": user["roles"],
    }


@app.post("/auth/introspect", response_model=IntrospectResponse)
def introspect(request: Request, body: IntrospectRequest | None = None):
    corr_id = request.headers.get("X-Correlation-Id", "sin-corr-id")
    token = (body.token if body else None) or request.cookies.get(COOKIE_NAME)
    print(f"[AUTH SERVICE] Recibida validacion (/auth/introspect) corr={corr_id}")
    session = _get_valid_session(token)

    if session is None:
        print(f"[AUTH SERVICE] Validacion DENEGADA corr={corr_id}: sesion invalida o expirada")
        return IntrospectResponse(active=False)

    print(
        f"[AUTH SERVICE] Validacion APROBADA corr={corr_id} -> "
        f"usuario='{session['username']}', roles={session['roles']}"
    )
    return IntrospectResponse(
        active=True,
        user_id=session["user_id"],
        username=session["username"],
        roles=session["roles"],
        exp=int(session["exp"]),
    )


@app.get("/auth/me")
def get_current_user(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    session = _get_valid_session(token)
    if session is None:
        raise HTTPException(status_code=401, detail="Sesion invalida o expirada")
    return {
        "user_id": session["user_id"],
        "username": session["username"],
        "roles": session["roles"],
    }


@app.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    body: IntrospectRequest | None = None,
):
    corr_id = request.headers.get("X-Correlation-Id", "sin-corr-id")
    token = (body.token if body else None) or request.cookies.get(COOKIE_NAME)
    if token:
        SESSIONS.pop(token, None)
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )
    print(f"[AUTH SERVICE] Sesion revocada (/auth/logout) corr={corr_id}")
    return {"message": "Sesion cerrada"}


@app.post("/auth/register", status_code=201)
def register(body: RegisterRequest, request: Request):
    corr_id = request.headers.get("X-Correlation-Id", "sin-corr-id")
    correo = body.correo.strip().lower()
    nombre = body.nombre.strip()
    collection = get_users_collection()

    if len(nombre) < 2:
        raise HTTPException(status_code=400, detail="Nombre demasiado corto")

    try:
        usuario = collection.find_one({"correo": correo})
        if usuario is None:
            user_id = f"CLI-{uuid4().hex}"
            nuevo_usuario = {
                "user_id": user_id,
                "nombre": nombre,
                "correo": correo,
                "username": correo,
                "telefono": body.telefono,
                "password_hash": hash_password(body.clave),
                "roles": ["cliente"],
                "estado": "pendiente_perfil",
                "created_at": datetime.now(timezone.utc),
            }
            try:
                collection.insert_one(nuevo_usuario)
            except DuplicateKeyError:
                raise HTTPException(status_code=409, detail="El correo ya esta registrado")
        else:
            if (
                usuario.get("estado") != "pendiente_perfil"
                or not verify_password(body.clave, usuario.get("password_hash", ""))
                or usuario.get("nombre") != nombre
                or usuario.get("telefono") != body.telefono
            ):
                raise HTTPException(status_code=409, detail="El correo ya esta registrado")
            user_id = usuario["user_id"]
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Base de datos no disponible") from exc

    try:
        crear_perfil_cliente(
            user_id=user_id,
            nombre=nombre,
            correo=correo,
            telefono=body.telefono,
        )
    except ClientsServiceError as exc:
        raise HTTPException(
            status_code=503,
            detail="Registro pendiente: no se pudo crear el perfil",
        ) from exc

    try:
        resultado = collection.update_one(
            {"user_id": user_id, "estado": "pendiente_perfil"},
            {"$set": {"estado": "activo"}},
        )
        if resultado.matched_count != 1:
            raise HTTPException(status_code=503, detail="No fue posible activar la cuenta")
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="No fue posible actualizar la identidad") from exc

    print(f"[AUTH SERVICE] Registro completado corr={corr_id} user_id={user_id}")
    return {"clienteId": user_id, "correo": correo, "rol": "cliente"}