import hmac
import os
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse


@dataclass
class CallerContext:
    user_id: str | None
    username: str | None
    roles: list[str]
    internal_service: str | None
    correlation_id: str

    def has_any_role(self, allowed: tuple[str, ...]) -> bool:
        return any(role in self.roles for role in allowed)

    @property
    def is_staff(self) -> bool:
        return self.has_any_role(("admin", "operador"))

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles


def verify_internal_key_middleware(
    service_name: str,
    env_var_name: str,
    protected_prefixes: tuple[str, ...],
):
    """Genera un middleware HTTP que exige X-Internal-Key en rutas privadas."""

    async def _middleware(request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-Id", "sin-corr-id")
        if any(request.url.path.startswith(prefix) for prefix in protected_prefixes):
            expected = os.getenv(env_var_name, "")
            received = request.headers.get("X-Internal-Key", "")

            if not expected:
                print(
                    f"[BACKEND {service_name}] ERROR (503) corr={corr_id}: "
                    f"variable {env_var_name} no configurada"
                )
                return JSONResponse(
                    status_code=503,
                    content={"detail": "Credencial interna no configurada"},
                )

            if not received or not hmac.compare_digest(received, expected):
                print(
                    f"[BACKEND {service_name}] BLOQUEADO (403) corr={corr_id}: "
                    f"X-Internal-Key invalida o ausente en {request.method} {request.url.path}"
                )
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Acceso interno no autorizado"},
                )

            print(
                f"[BACKEND {service_name}] SECRETO OK corr={corr_id}: "
                f"{request.method} {request.url.path}"
            )

        response = await call_next(request)
        response.headers["X-Correlation-Id"] = corr_id
        return response

    return _middleware


def get_caller_context(request: Request) -> CallerContext:
    raw_roles = request.headers.get("X-Authenticated-Roles", "")
    roles = [r.strip().lower() for r in raw_roles.split(",") if r.strip()]
    return CallerContext(
        user_id=request.headers.get("X-Authenticated-User-Id") or None,
        username=request.headers.get("X-Authenticated-User") or None,
        roles=roles,
        internal_service=request.headers.get("X-Internal-Service") or None,
        correlation_id=request.headers.get("X-Correlation-Id", "sin-corr-id"),
    )


def require_roles(
    service_name: str,
    *allowed_roles: str,
    allow_internal_services: tuple[str, ...] = (),
):
    """Dependencia FastAPI que valida perfil/rol segun el verbo HTTP en el backend."""

    allowed_tuple = tuple(r.lower() for r in allowed_roles)

    def _checker(
        request: Request,
        caller: CallerContext = Depends(get_caller_context),
    ) -> CallerContext:
        if caller.internal_service and caller.internal_service in allow_internal_services:
            print(
                f"[BACKEND {service_name}] AUTORIZADO (servicio interno='{caller.internal_service}') "
                f"corr={caller.correlation_id} en {request.method} {request.url.path}"
            )
            return caller

        if not caller.user_id and not caller.roles:
            print(
                f"[BACKEND {service_name}] DENEGADO (401) corr={caller.correlation_id}: "
                f"sin identidad propagada en {request.method} {request.url.path}"
            )
            raise HTTPException(
                status_code=401,
                detail="Identidad no autenticada en backend",
            )

        if allowed_tuple and not caller.has_any_role(allowed_tuple):
            print(
                f"[BACKEND {service_name}] DENEGADO (403) corr={caller.correlation_id}: "
                f"usuario='{caller.username}' roles={caller.roles} sin permiso para "
                f"{request.method} {request.url.path} (requiere {list(allowed_tuple)})"
            )
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Perfil sin permiso para {request.method} {request.url.path}. "
                    f"Se requiere rol: {', '.join(allowed_tuple)}"
                ),
            )

        print(
            f"[BACKEND {service_name}] AUTORIZADO corr={caller.correlation_id}: "
            f"usuario='{caller.username}' roles={caller.roles} en {request.method} {request.url.path}"
        )
        return caller

    return _checker