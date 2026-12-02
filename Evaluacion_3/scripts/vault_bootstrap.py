import os
import time
import httpx


SERVICES = {
    "auth_service": ("AUTH", "CLIENTS"),
    "clients": ("CLIENTS",),
    "inventory": ("INVENTORY",),
    "orders": ("ORDERS", "INVENTORY"),
    "payments": ("PAYMENTS", "ORDERS"),
    "graphql_gateway": (
        "GRAPHQL", "ORDERS", "INVENTORY", "CLIENTS"
    ),
    "api_gateway": (
        "AUTH", "CLIENTS", "INVENTORY",
        "ORDERS", "PAYMENTS", "GRAPHQL"
    ),
}


def main():
    addr = os.environ["VAULT_ADDR"].rstrip("/")

    with httpx.Client(
        base_url=addr,
        headers={
            "X-Vault-Token": os.environ["VAULT_ROOT_TOKEN"]
        },
        timeout=5
    ) as http:

        for _ in range(60):
            try:
                if http.get("/v1/sys/health").status_code == 200:
                    break
            except httpx.RequestError:
                pass

            time.sleep(1)
        else:
            raise SystemExit("Vault no disponible")

        for service, keys in SERVICES.items():

            data = {
                f"{key}_INTERNAL_KEY":
                os.environ[f"{key}_INTERNAL_KEY"]
                for key in keys
            }

            policy = f"doggys-{service}"

            resp = http.post(
                f"/v1/secret/data/services/{service}",
                json={"data": data}
            )
            resp.raise_for_status()

            resp = http.put(
                f"/v1/sys/policies/acl/{policy}",
                json={
                    "policy": (
                        f'path "secret/data/services/{service}" '
                        '{ capabilities = ["read"] }'
                    )
                }
            )
            resp.raise_for_status()

            token = os.environ[
                f"VAULT_TOKEN_{service.upper()}"
            ]

            lookup = http.post(
                "/v1/auth/token/lookup",
                json={"token": token}
            )

            if lookup.status_code == 200:
                http.post(
                    "/v1/auth/token/revoke",
                    json={"token": token}
                ).raise_for_status()

            resp = http.post(
                "/v1/auth/token/create",
                json={
                    "id": token,
                    "policies": [policy],
                    "no_default_policy": True,
                    "ttl": "24h",
                    "explicit_max_ttl": "24h",
                    "renewable": False
                }
            )
            resp.raise_for_status()

            if resp.json()["auth"]["client_token"] != token:
                raise RuntimeError(
                    "Identificador de token inesperado"
                )

            print(
                f"[VAULT] Politica y credencial acotada "
                f"preparadas para {service}",
                flush=True
            )

        print("[VAULT] Bootstrap OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (httpx.HTTPError, KeyError, RuntimeError) as exc:
        print(
            f"[VAULT] Bootstrap fallido: "
            f"{type(exc).__name__}",
            flush=True
        )
        raise SystemExit(1)