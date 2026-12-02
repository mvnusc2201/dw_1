from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import subprocess
import time
from uuid import uuid4

import httpx

BASE = "http://127.0.0.1:5500"

@contextmanager
def login(name="cliente", password="cliente123"):
    with httpx.Client(base_url=BASE, timeout=20) as c:
        r = c.post("/auth/login", json={"username": name, "password": password})
        assert r.status_code == 200, f"Login {name}: HTTP {r.status_code}"
        yield c


def product(stock=2):
    with login("admin", "admin123") as c:
        r = c.post("/api/v1/products", json={"nombre": f"Prueba {uuid4().hex[:10]}", "precio": 1000, "stock": stock, "disponible": True})
        assert r.status_code == 201, r.text
        return r.json()["created"]["id"]


def stock(pid):
    with httpx.Client(base_url=BASE, timeout=20) as c:
        r = c.get(f"/api/v1/products/{pid}")
        assert r.status_code == 200, r.text
        return r.json()["product"]["stock"]


def test_p10_atomic_stock_two_customers():
    pid = product(1)
    def buy(name):
        with login(name) as c:
            return c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1}, headers={"X-Idempotency-Key": uuid4().hex})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(buy, ["cliente", "cliente2"]))
    assert sorted(r.status_code for r in results) == [201, 409], [r.text for r in results]
    assert stock(pid) == 0
    winner = next(r.json()["created"] for r in results if r.status_code == 201)
    assert winner["total"] == 1000
    print(f"P10 pedido={winner['id']} stock_final=0")


def test_p11_idempotent_retry_and_changed_payload():
    pid = product(5)
    key = uuid4().hex
    with login() as c:
        h = {"X-Idempotency-Key": key}
        a = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 2}, headers=h)
        assert a.status_code == 201, a.text
        b = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 2}, headers=h)
        assert b.status_code == 200, b.text
        assert a.json()["created"]["id"] == b.json()["created"]["id"]
        conflict = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1}, headers=h)
        assert conflict.status_code == 409
        assert stock(pid) == 3
        bad = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 0})
        assert bad.status_code == 422
        assert stock(pid) == 3
        print(f"P11 pedido={a.json()['created']['id']} corr={a.headers.get('X-Correlation-Id')} stock_final=3")


def test_p12_inventory_reserve_release_idempotent():
    pid = product(3)
    program = r'''
import os, sys, httpx
pid, rid = sys.argv[1:]
secret = httpx.get(os.environ['VAULT_ADDR'] + '/v1/secret/data/services/orders', headers={'X-Vault-Token': os.environ['VAULT_TOKEN']}, timeout=5)
assert secret.status_code == 200
key = secret.json()['data']['data']['INVENTORY_INTERNAL_KEY']
h = {'X-Internal-Key': key, 'X-Internal-Service': 'orders', 'X-Correlation-Id': 'P12-'+rid}
url = 'http://inventory:9102/productos/' + pid + '/reservas'
for _ in range(2):
    r = httpx.post(url, json={'reserva_id': rid, 'cantidad': 2}, headers=h, timeout=5)
    assert r.status_code == 201, r.status_code
    assert r.json()['stock_restante'] == 1
for expected in (True, False):
    r = httpx.delete(url + '/' + rid, headers=h, timeout=5)
    assert r.status_code == 200, r.status_code
    assert r.json()['liberada'] == expected
print('P12: reserva y compensacion idempotentes')
'''
    r = subprocess.run(["docker", "compose", "exec", "-T", "orders", "python", "-c", program, pid, uuid4().hex[:24]], capture_output=True, text=True, timeout=45)
    assert r.returncode == 0, r.stderr
    print(r.stdout)
    assert stock(pid) == 3


def test_p13_vault_scope_and_private_secret():
    program = r'''
import os, httpx
base = os.environ['VAULT_ADDR'] + '/v1/secret/data/services/'
h = {'X-Vault-Token': os.environ['VAULT_TOKEN']}
assert httpx.get(base + 'inventory', headers=h, timeout=5).status_code == 200
assert httpx.get(base + 'api_gateway', headers=h, timeout=5).status_code == 403
assert httpx.get('http://inventory:9102/productos', timeout=5).status_code == 403
print('P13: lectura propia 200, lectura ajena 403, backend sin clave 403')
'''
    r = subprocess.run(["docker", "compose", "exec", "-T", "inventory", "python", "-c", program], capture_output=True, text=True, timeout=40)
    assert r.returncode == 0, r.stderr
    print(r.stdout)


def wait_catalog():
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            if httpx.get(BASE + "/api/v1/products", timeout=3).status_code == 200:
                return
        except httpx.RequestError:
            pass
        time.sleep(1)
    raise AssertionError("Inventory no se recupero dentro de 45 s (limite operativo del protocolo)")


def test_p14_dependency_failure_and_recovery():
    pid = product(5)
    with login() as c:
        order = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1}, headers={"X-Idempotency-Key": uuid4().hex})
        assert order.status_code == 201, order.text
        oid = order.json()["created"]["id"]
        before = c.get("/api/v1/orders").json()["orders"]
        query = {"query": "query($id:String!){resumenPedido(pedidoId:$id){pedidoId producto{nombre precio}}}", "variables": {"id": oid}}
        subprocess.run(["docker", "compose", "stop", "inventory"], check=True, timeout=45)
        try:
            down = c.get("/api/v1/products")
            assert down.status_code in (502, 503), down.text
            failed = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1})
            assert failed.status_code in (502, 503), failed.text
            gql = c.post("/graphql", json=query)
            assert gql.status_code in (502, 503) or (gql.status_code == 200 and gql.json().get("errors")), gql.text
            after = c.get("/api/v1/orders").json()["orders"]
            assert {p['id'] for p in before} == {p['id'] for p in after}
            print(f"P14 fallo corr={failed.headers.get('X-Correlation-Id')} HTTP={failed.status_code} sin pedido nuevo")
        finally:
            subprocess.run(["docker", "compose", "start", "inventory"], check=True, timeout=45)
            wait_catalog()
        assert stock(pid) == 4
        ok = c.post("/graphql", json=query)
        assert ok.status_code == 200 and not ok.json().get("errors"), ok.text
        assert ok.json()["data"]["resumenPedido"]["pedidoId"] == oid
        retry = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1}, headers={"X-Idempotency-Key": uuid4().hex})
        assert retry.status_code == 201, retry.text
        assert stock(pid) == 3
        print(f"P14 recuperacion pedido={retry.json()['created']['id']} corr={retry.headers.get('X-Correlation-Id')}")


def test_p15_logout_revokes_session():
    with login() as c:
        assert c.get("/api/v1/orders").status_code == 200
        assert c.post("/auth/logout").status_code in (200, 204)
        assert c.get("/api/v1/orders").status_code == 401
        assert c.post("/graphql", json={"query": "{misPedidos{pedidoId}}"}).status_code == 401


def test_p16_concurrent_same_idempotency_key():
    pid = product(10)
    key = uuid4().hex
    def buy(_):
        with login() as c:
            return c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 2}, headers={"X-Idempotency-Key": key})
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(buy, range(2)))
    assert sorted(r.status_code for r in results) == [200, 201], [r.text for r in results]
    assert len({r.json()["created"]["id"] for r in results}) == 1
    assert stock(pid) == 8
    print(f"P16 pedido={results[0].json()['created']['id']} stock_final=8")


def test_p17_payment_recovery_when_orders_unavailable():
    pid = product(5)
    with login() as c:
        order = c.post("/api/v1/orders", json={"producto_id": pid, "cantidad": 1}, headers={"X-Idempotency-Key": uuid4().hex})
        assert order.status_code == 201, order.text
        oid = order.json()["created"]["id"]
        payment = c.post("/api/v1/payments", json={"pedido_id": oid})
        assert payment.status_code == 201, payment.text
        payid = payment.json()["payment"]["id"]
        path = f"/api/v1/payments/{payid}"
        subprocess.run(["docker", "compose", "stop", "orders"], check=True, timeout=45)
        try:
            failed = c.put(path + "/confirm")
            assert failed.status_code in (502, 503), failed.text
            pending = c.get(path)
            assert pending.status_code == 200 and pending.json()["payment"]["estado"] == "pendiente", pending.text
            print(f"P17 fallo corr={failed.headers.get('X-Correlation-Id')} pago={payid} pendiente")
        finally:
            subprocess.run(["docker", "compose", "start", "orders"], check=True, timeout=45)
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    if c.get(f"/api/v1/orders/{oid}", timeout=3).status_code == 200:
                        break
                except httpx.RequestError:
                    pass
                time.sleep(1)
            else:
                raise AssertionError("Orders no se recupero dentro del limite operativo de 45 s")
        confirmed = c.put(path + "/confirm")
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["payment"]["estado"] == "pagado"
        assert c.get(f"/api/v1/orders/{oid}").json()["order"]["estado"] == "pagado"
        assert c.put(path + "/confirm").status_code == 409
        print(f"P17 recuperacion corr={confirmed.headers.get('X-Correlation-Id')} pedido={oid} pago={payid}")
