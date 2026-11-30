"""Diagnostic : que voit réellement le serveur Django en cours d'exécution ?

Interroge la sonde /api/health qui expose déjà l'état de la configuration
Meta, et compare avec ce que le processus devrait avoir chargé.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("KIM_BASE_URL", "http://127.0.0.1:8000")


def get(path: str):
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=8) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()
    except Exception as exc:
        return 0, str(exc)


status, body = get("/api/health")
print(f"/api/health -> {status}")
try:
    payload = json.loads(body)
    print("  whatsapp configuré :", payload.get("whatsapp"))
    print("  ai                 :", payload.get("ai"))
except Exception:
    print("  corps :", body[:200])

status, body = get(
    "/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=verify-local&hub.challenge=CHAL"
)
print(f"/webhook (token verify-local) -> {status} : {body[:120]}")
