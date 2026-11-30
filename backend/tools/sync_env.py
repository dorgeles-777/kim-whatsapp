"""Recopie de .env.example vers .env en conservant les valeurs déjà saisies.

Utile après une évolution de .env.example : on applique les nouvelles clés
sans écraser les secrets renseignés par l'utilisateur.
"""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(BACKEND_DIR, ".env.example")
TARGET = os.path.join(BACKEND_DIR, ".env")

SECRET_MARKERS = ("KEY", "PASSWORD", "SECRET", "TOKEN")


def parse(path: str) -> dict:
    values = {}
    if not os.path.exists(path):
        return values
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def main() -> int:
    if not os.path.exists(EXAMPLE):
        print(f"Fichier introuvable : {EXAMPLE}")
        return 1

    current = parse(TARGET)
    result = []
    with open(EXAMPLE, encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                result.append(line.rstrip("\n"))
                continue
            key, value = stripped.split("=", 1)
            key = key.strip()
            if key in current and any(marker in key.upper() for marker in SECRET_MARKERS):
                # On ne touche jamais aux secrets déjà renseignés.
                result.append(f"{key}={current[key]}")
            elif key in current and current[key]:
                result.append(f"{key}={current[key]}")
            else:
                result.append(f"{key}={value.strip()}")
    with open(TARGET, "w", encoding="utf-8") as handle:
        handle.write("\n".join(result) + "\n")

    print(f"{TARGET} mis à jour depuis .env.example")
    print("DEBUG =", parse(TARGET).get("DEBUG"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
