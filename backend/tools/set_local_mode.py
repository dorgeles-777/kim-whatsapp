"""Force les réglages de développement local dans le fichier .env.

En local, on veut DEBUG=true : la redirection HTTPS, les cookies « secure »
et HSTS sont des règles de production qui casseraient l'usage sur
127.0.0.1. Ce script ne touche qu'aux clés de développement listées ici.
"""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(BACKEND_DIR, ".env")

LOCAL_VALUES = {
    "DEBUG": "true",
    "SECURE_SSL_REDIRECT": "false",
    "SECURE_HSTS_SECONDS": "0",
}


def main() -> int:
    if not os.path.exists(TARGET):
        print(f"Fichier introuvable : {TARGET}")
        print("Copiez .env.example vers .env d'abord.")
        return 1

    with open(TARGET, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    seen = set()
    result = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in LOCAL_VALUES:
                result.append(f"{key}={LOCAL_VALUES[key]}")
                seen.add(key)
                continue
        result.append(line)

    for key, value in LOCAL_VALUES.items():
        if key not in seen:
            result.append(f"{key}={value}")

    with open(TARGET, "w", encoding="utf-8") as handle:
        handle.write("\n".join(result) + "\n")

    print("Réglages locaux appliqués :")
    for key, value in LOCAL_VALUES.items():
        print(f"  {key}={value}")
    print("\nEn production, Render force DEBUG=false (render.yaml).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
