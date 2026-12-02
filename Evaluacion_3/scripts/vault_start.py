import os
import sys
import time
import httpx


def main():
    service = os.environ["VAULT_SERVICE_NAME"]
    vault_addr = os.environ["VAULT_ADDR"].rstrip("/")
    vault_token = os.environ["VAULT_TOKEN"]

    if len(sys.argv) < 2:
        raise SystemExit("Falta el comando de inicio del servicio")

    with httpx.Client(
        base_url=vault_addr,
        headers={"X-Vault-Token": vault_token},
        timeout=5,
    ) as http:

        for attempt in range(60):
            try:
                response = http.get(
                    f"/v1/secret/data/services/{service}"
                )

                if response.status_code == 200:
                    secrets = response.json()["data"]["data"]

                    if not secrets:
                        raise RuntimeError(
                            "No se encontraron secretos"
                        )

                    for key, value in secrets.items():
                        if not key.endswith("_INTERNAL_KEY"):
                            raise RuntimeError(
                                "Variable no autorizada"
                            )

                        os.environ[key] = str(value)

                    print(
                        f"[VAULT] Servicio {service}: "
                        f"{len(secrets)} secretos recuperados "
                        "correctamente",
                        flush=True,
                    )

                    break

                if attempt % 5 == 0:
                    print(
                        f"[VAULT] {service}: esperando "
                        f"credenciales (HTTP "
                        f"{response.status_code})",
                        flush=True,
                    )

            except httpx.RequestError:
                if attempt % 5 == 0:
                    print(
                        f"[VAULT] {service}: esperando Vault",
                        flush=True,
                    )

            time.sleep(2)

        else:
            raise SystemExit(
                f"[VAULT] {service}: no fue posible "
                "recuperar las credenciales"
            )

    os.environ.pop("VAULT_TOKEN", None)

    print(
        f"[STARTUP] Iniciando servicio {service}",
        flush=True,
    )

    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()