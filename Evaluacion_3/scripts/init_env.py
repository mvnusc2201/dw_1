from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / ".env"

original = path.read_text(encoding="utf-8-sig") if path.exists() else ""

keys = [
    line.split("=", 1)[0].strip()
    for line in original.splitlines()
    if "=" in line and not line.lstrip().startswith("#")
]

services = (
    "AUTH_SERVICE",
    "CLIENTS",
    "INVENTORY",
    "ORDERS",
    "PAYMENTS",
    "GRAPHQL_GATEWAY",
    "API_GATEWAY",
)

required = [
    f"{s}_INTERNAL_KEY"
    for s in (
        "AUTH",
        "CLIENTS",
        "INVENTORY",
        "ORDERS",
        "PAYMENTS",
        "GRAPHQL",
    )
]

required += ["VAULT_ROOT_TOKEN"] + [
    f"VAULT_TOKEN_{s}" for s in services
]

updates = []

for key in required:
    if key not in keys:
        updates.append(f"{key}={secrets.token_hex(32)}")
    else:
        for line in original.splitlines():
            if line.partition("=")[0].strip() == key:
                value = line.partition("=")[2].strip().strip('"\'')
                if (
                    not value
                    or value.startswith("change-me")
                    or value.startswith("REEMPLAZAR")
                ):
                    raise SystemExit(
                        f"{key} tiene un valor de plantilla; "
                        "elimina esa linea de .env y repite el script"
                    )

for key, default in (
    ("SESSION_TTL_SECONDS", "1800"),
    ("COOKIE_SECURE", "false"),
):
    if key not in keys:
        updates.append(f"{key}={default}")

if updates:
    path.write_text(
        original.rstrip() + "\n" + "\n".join(updates) + "\n",
        encoding="utf-8",
    )

print(
    f".env preparado ({len(updates)} variables agregadas); "
    "no publicar ni mostrar su contenido."
)