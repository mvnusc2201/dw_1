import os

import httpx
import strawberry
from fastapi import FastAPI
from graphql import GraphQLError
from graphql.language import ast as gql_ast
from graphql.validation import ValidationRule
from strawberry.extensions import AddValidationRules, QueryDepthLimiter
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info

from services.common_security import get_caller_context, verify_internal_key_middleware


ORDERS_URL = os.getenv("ORDERS_URL", "http://orders:9103")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://inventory:9102")
ORDERS_INTERNAL_KEY = os.getenv("ORDERS_INTERNAL_KEY", "")
INVENTORY_INTERNAL_KEY = os.getenv("INVENTORY_INTERNAL_KEY", "")


class StrictMaxDepthRule(ValidationRule):
    """Limita la profundidad maxima en todas las consultas GraphQL (incluida introspeccion)."""

    max_depth = 4

    def _calc_depth(
        self,
        selection_set,
        current: int = 0,
        visited_fragments: set[str] | None = None,
    ) -> int:
        if not selection_set:
            return current
        visited = visited_fragments or set()
        max_seen = current

        for sel in selection_set.selections:
            if isinstance(sel, gql_ast.FieldNode):
                depth = self._calc_depth(sel.selection_set, current + 1, visited)
                if depth > max_seen:
                    max_seen = depth
            elif isinstance(sel, gql_ast.InlineFragmentNode):
                depth = self._calc_depth(sel.selection_set, current, visited)
                if depth > max_seen:
                    max_seen = depth
            elif isinstance(sel, gql_ast.FragmentSpreadNode):
                frag_name = sel.name.value
                if frag_name not in visited:
                    fragment = self.context.get_fragment(frag_name)
                    if fragment:
                        depth = self._calc_depth(
                            fragment.selection_set,
                            current,
                            visited | {frag_name},
                        )
                        if depth > max_seen:
                            max_seen = depth
        return max_seen

    def enter_operation_definition(self, node, *_args):
        depth = self._calc_depth(node.selection_set, 0)
        if depth > self.max_depth:
            print(
                f"[GRAPHQL GATEWAY] RECHAZADO: profundidad {depth} "
                f"excede maximo permitido ({self.max_depth})"
            )
            self.report_error(
                GraphQLError(
                    f"Consulta rechazada: profundidad {depth} excede el maximo permitido ({self.max_depth})",
                    nodes=node,
                )
            )


@strawberry.type
class Producto:
    id: str
    nombre: str
    descripcion: str | None
    precio: int
    stock: int
    disponible: bool


@strawberry.type
class ResumenPedido:
    pedido_id: str
    cliente_id: str
    cantidad: int
    estado: str
    total: int
    producto: Producto


def _build_downstream_headers(info: Info, internal_key: str) -> dict:
    request = info.context["request"]
    caller = get_caller_context(request)
    if not caller.user_id:
        raise Exception("No autenticado en GraphQL Gateway")

    return {
        "X-Internal-Key": internal_key,
        "X-Internal-Service": "graphql_gateway",
        "X-Authenticated-User-Id": caller.user_id,
        "X-Authenticated-User": caller.username or "",
        "X-Authenticated-Roles": ",".join(caller.roles),
        "X-Correlation-Id": caller.correlation_id,
    }


async def _fetch_producto(
    client: httpx.AsyncClient,
    producto_id: str,
    headers: dict,
) -> Producto:
    try:
        resp = await client.get(
            f"{INVENTORY_URL}/productos/{producto_id}",
            headers=headers,
        )
    except httpx.RequestError as exc:
        raise Exception("Dependencia privada Inventory Service no disponible") from exc

    if resp.status_code != 200:
        raise Exception(
            f"No se pudo obtener el producto desde Inventory (HTTP {resp.status_code})"
        )

    producto = resp.json()
    return Producto(
        id=producto["id"],
        nombre=producto["nombre"],
        descripcion=producto.get("descripcion"),
        precio=producto["precio"],
        stock=producto["stock"],
        disponible=producto["disponible"],
    )


@strawberry.type
class Query:
    @strawberry.field
    async def resumen_pedido(self, info: Info, pedido_id: str) -> ResumenPedido:
        orders_headers = _build_downstream_headers(info, ORDERS_INTERNAL_KEY)
        inv_headers = _build_downstream_headers(info, INVENTORY_INTERNAL_KEY)
        corr_id = orders_headers["X-Correlation-Id"]

        print(f"[GRAPHQL GATEWAY] Query resumenPedido corr={corr_id} pedido_id={pedido_id}")
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                pedido_resp = await client.get(
                    f"{ORDERS_URL}/pedidos/{pedido_id}",
                    headers=orders_headers,
                )
            except httpx.RequestError as exc:
                raise Exception("Dependencia privada Orders Service no disponible") from exc

            if pedido_resp.status_code == 403:
                raise Exception("Acceso denegado: no tienes permiso para consultar este pedido")
            if pedido_resp.status_code == 404:
                raise Exception("Pedido no encontrado")
            if pedido_resp.status_code != 200:
                raise Exception(f"Error consultando Orders Service (HTTP {pedido_resp.status_code})")

            pedido = pedido_resp.json()
            producto = await _fetch_producto(client, pedido["producto_id"], inv_headers)

        return ResumenPedido(
            pedido_id=pedido["id"],
            cliente_id=pedido["cliente_id"],
            cantidad=pedido["cantidad"],
            estado=pedido["estado"],
            total=pedido["total"],
            producto=producto,
        )

    @strawberry.field
    async def mis_pedidos(self, info: Info) -> list[ResumenPedido]:
        orders_headers = _build_downstream_headers(info, ORDERS_INTERNAL_KEY)
        inv_headers = _build_downstream_headers(info, INVENTORY_INTERNAL_KEY)
        corr_id = orders_headers["X-Correlation-Id"]

        print(f"[GRAPHQL GATEWAY] Query misPedidos corr={corr_id}")
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                pedidos_resp = await client.get(
                    f"{ORDERS_URL}/pedidos",
                    headers=orders_headers,
                )
            except httpx.RequestError as exc:
                raise Exception("Dependencia privada Orders Service no disponible") from exc

            if pedidos_resp.status_code == 403:
                raise Exception("Acceso denegado en Orders Service")
            if pedidos_resp.status_code != 200:
                raise Exception(f"Error consultando pedidos (HTTP {pedidos_resp.status_code})")

            pedidos = pedidos_resp.json()
            resultados: list[ResumenPedido] = []
            for pedido in pedidos:
                producto = await _fetch_producto(client, pedido["producto_id"], inv_headers)
                resultados.append(
                    ResumenPedido(
                        pedido_id=pedido["id"],
                        cliente_id=pedido["cliente_id"],
                        cantidad=pedido["cantidad"],
                        estado=pedido["estado"],
                        total=pedido["total"],
                        producto=producto,
                    )
                )
            return resultados


schema = strawberry.Schema(
    query=Query,
    extensions=[
        QueryDepthLimiter(max_depth=4),
        AddValidationRules([StrictMaxDepthRule]),
    ],
)

graphql_app = GraphQLRouter(schema)

app = FastAPI(title="GraphQL Gateway - Doggy's")

app.middleware("http")(
    verify_internal_key_middleware(
        service_name="GRAPHQL",
        env_var_name="GRAPHQL_INTERNAL_KEY",
        protected_prefixes=("/graphql",),
    )
)

app.include_router(graphql_app, prefix="/graphql")


@app.get("/health")
def health():
    return {"status": "OK", "service": "graphql-gateway"}