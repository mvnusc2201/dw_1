from contextlib import contextmanager
import socket
import subprocess
from uuid import uuid4

import httpx


BASE_URL = "http://localhost:5500"


@contextmanager
def _login(username: str, password: str):
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        resp = client.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        assert resp.status_code == 200, f"Login fallo para {username}: {resp.text}"
        assert "session_token" in client.cookies
        yield client


def _get_available_product(client: httpx.Client) -> dict:
    resp = client.get("/api/v1/products")
    assert resp.status_code == 200
    products = resp.json()["products"]
    disponibles = [p for p in products if p["available"] and (p.get("stock") or 0) > 0]
    assert disponibles, "No hay productos disponibles; ejecuta primero seed_eval3.py"
    return disponibles[0]


def test_01_private_backend_ports_are_closed():
    """Verifica que los microservicios privados y MongoDB en Docker no publiquen puertos al host."""
    contenedores_privados = [
        "doggys-mongodb",
        "doggys-auth-service",
        "doggys-clients",
        "doggys-inventory",
        "doggys-orders",
        "doggys-payments",
        "doggys-graphql-gateway",
    ]
    for nombre in contenedores_privados:
        res = subprocess.run(
            ["docker", "port", nombre],
            capture_output=True,
            text=True,
            check=True,
        )
        assert res.stdout.strip() == "", (
            f"El contenedor privado {nombre} tiene puertos publicados: {res.stdout.strip()}"
        )

    puertos_microservicios = [8100, 9101, 9102, 9103, 9104, 9105]
    for port in puertos_microservicios:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            resultado = sock.connect_ex(("127.0.0.1", port))
            assert resultado != 0, f"El puerto privado {port} sigue expuesto al host"


def test_02_public_catalog_and_unauthenticated_rejection():
    """Catalogo publico responde 200; rutas protegidas sin sesion responden 401."""
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as anon:
        cat = anon.get("/api/v1/products")
        assert cat.status_code == 200
        assert cat.headers.get("X-Correlation-Id")
        assert len(cat.json()["products"]) >= 1

        assert anon.get("/api/v1/orders").status_code == 401
        assert anon.post("/api/v1/products", json={"nombre": "Test", "precio": 1000}).status_code == 401
        assert anon.get("/api/v1/clients").status_code == 401
        assert anon.post("/graphql", json={"query": "{ misPedidos { pedidoId } }"}).status_code == 401


def test_03_inventory_verbs_by_role():
    """POST/PUT/DELETE en inventory solo permitidos para admin; cliente y operador reciben 403."""
    with (
        _login("cliente", "cliente123") as cli,
        _login("operador", "operador123") as op,
        _login("admin", "admin123") as adm,
    ):
        payload = {
            "nombre": "Hot Dog Prueba RBAC",
            "descripcion": "Creado en prueba automatizada",
            "precio": 4990,
            "stock": 10,
            "disponible": True,
        }

        assert cli.post("/api/v1/products", json=payload).status_code == 403
        assert op.post("/api/v1/products", json=payload).status_code == 403

        created_resp = adm.post("/api/v1/products", json=payload)
        assert created_resp.status_code == 201
        prod_id = created_resp.json()["created"]["id"]

        assert cli.put(f"/api/v1/products/{prod_id}", json={"precio": 100}).status_code == 403
        assert op.put(f"/api/v1/products/{prod_id}", json={"precio": 100}).status_code == 403
        assert cli.delete(f"/api/v1/products/{prod_id}").status_code == 403
        assert op.delete(f"/api/v1/products/{prod_id}").status_code == 403

        upd = adm.put(f"/api/v1/products/{prod_id}", json={"precio": 5200})
        assert upd.status_code == 200
        assert upd.json()["updated"]["precio"] == 5200

        deleted = adm.delete(f"/api/v1/products/{prod_id}")
        assert deleted.status_code == 200


def test_04_orders_ownership_verbs_and_idempotency():
    """Prueba creacion idempotente, aislamiento entre clientes y verbos PUT/DELETE por rol."""
    with (
        _login("cliente", "cliente123") as cli1,
        _login("cliente2", "cliente123") as cli2,
        _login("operador", "operador123") as op,
        _login("admin", "admin123") as adm,
    ):
        prod = _get_available_product(cli1)
        idem_key = f"idem-{uuid4().hex[:12]}"

        assert op.post("/api/v1/orders", json={"producto_id": prod["id"], "cantidad": 1}).status_code == 403

        r1 = cli1.post(
            "/api/v1/orders",
            json={"producto_id": prod["id"], "cantidad": 2},
            headers={"X-Idempotency-Key": idem_key},
        )
        assert r1.status_code == 201
        order = r1.json()["created"]
        order_id = order["id"]
        assert order["total"] == prod["price_clp"] * 2
        assert order["cliente_id"] == "CLI-0001"

        r2 = cli1.post(
            "/api/v1/orders",
            json={"producto_id": prod["id"], "cantidad": 2},
            headers={"X-Idempotency-Key": idem_key},
        )
        assert r2.status_code == 200
        assert r2.json()["created"]["id"] == order_id

        assert cli2.get(f"/api/v1/orders/{order_id}").status_code == 403
        assert cli1.put(f"/api/v1/orders/{order_id}/status", json={"estado": "pagado"}).status_code == 403
        assert cli1.delete(f"/api/v1/orders/{order_id}").status_code == 403

        upd = op.put(f"/api/v1/orders/{order_id}/status", json={"estado": "preparando"})
        assert upd.status_code == 200
        assert upd.json()["updated"]["estado"] == "preparando"
        assert op.delete(f"/api/v1/orders/{order_id}").status_code == 403

        assert adm.delete(f"/api/v1/orders/{order_id}").status_code == 200


def test_05_payments_flow_ownership_and_duplicate_prevention():
    """Flujo completo de pedido + pago + confirmacion, bloqueando pago ajeno y duplicados."""
    with (
        _login("cliente", "cliente123") as cli1,
        _login("cliente2", "cliente123") as cli2,
    ):
        prod = _get_available_product(cli1)
        order_resp = cli1.post(
            "/api/v1/orders",
            json={"producto_id": prod["id"], "cantidad": 1},
        )
        assert order_resp.status_code == 201
        order_id = order_resp.json()["created"]["id"]

        assert cli2.post("/api/v1/payments", json={"pedido_id": order_id}).status_code == 403

        pay_resp = cli1.post("/api/v1/payments", json={"pedido_id": order_id})
        assert pay_resp.status_code == 201
        pago = pay_resp.json()["payment"]
        pago_id = pago["id"]
        assert pago["estado"] == "pendiente"

        assert cli1.post("/api/v1/payments", json={"pedido_id": order_id}).status_code == 409

        assert cli2.get(f"/api/v1/payments/{pago_id}").status_code == 403
        assert cli2.put(f"/api/v1/payments/{pago_id}/confirm").status_code == 403

        conf = cli1.put(f"/api/v1/payments/{pago_id}/confirm")
        assert conf.status_code == 200
        assert conf.json()["payment"]["estado"] == "pagado"

        check_order = cli1.get(f"/api/v1/orders/{order_id}")
        assert check_order.status_code == 200
        assert check_order.json()["order"]["estado"] == "pagado"


def test_06_clients_profile_isolation_and_verbs():
    """Cliente solo consulta/edita su propio perfil; DELETE solo admin."""
    with (
        _login("cliente", "cliente123") as cli1,
        _login("cliente2", "cliente123") as cli2,
    ):
        own = cli1.get("/api/v1/clients/CLI-0001")
        assert own.status_code == 200
        assert own.json()["client"]["user_id"] == "CLI-0001"

        assert cli2.get("/api/v1/clients/CLI-0001").status_code == 403
        assert cli2.put("/api/v1/clients/CLI-0001", json={"direccion": "Falsa 999"}).status_code == 403

        upd = cli1.put("/api/v1/clients/CLI-0001", json={"direccion": "Av. Pajaritos 4321, Maipu"})
        assert upd.status_code == 200
        assert upd.json()["updated"]["direccion"] == "Av. Pajaritos 4321, Maipu"
        assert cli1.delete("/api/v1/clients/CLI-0001").status_code == 403


def test_07_graphql_aggregation_permissions_and_depth_limit():
    """GraphQL agrega orders+inventory, conserva propiedad y rechaza profundidad > 4."""
    with (
        _login("cliente", "cliente123") as cli1,
        _login("cliente2", "cliente123") as cli2,
    ):
        prod = _get_available_product(cli1)
        order_id = cli1.post(
            "/api/v1/orders",
            json={"producto_id": prod["id"], "cantidad": 1},
        ).json()["created"]["id"]

        query_resumen = """
        query Resumen($id: String!) {
          resumenPedido(pedidoId: $id) {
            pedidoId
            clienteId
            cantidad
            estado
            total
            producto {
              id
              nombre
              precio
            }
          }
        }
        """

        ok_resp = cli1.post(
            "/graphql",
            json={"query": query_resumen, "variables": {"id": order_id}},
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()
        assert "errors" not in body
        resumen = body["data"]["resumenPedido"]
        assert resumen["pedidoId"] == order_id
        assert resumen["producto"]["nombre"] == prod["name"]

        denied_resp = cli2.post(
            "/graphql",
            json={"query": query_resumen, "variables": {"id": order_id}},
        )
        assert denied_resp.status_code == 200
        assert "errors" in denied_resp.json()

        deep_query = """
        query Profunda {
          __schema {
            types {
              fields {
                type {
                  ofType {
                    name
                  }
                }
              }
            }
          }
        }
        """
        deep_resp = cli1.post("/graphql", json={"query": deep_query})
        assert deep_resp.status_code == 200
        assert "errors" in deep_resp.json()