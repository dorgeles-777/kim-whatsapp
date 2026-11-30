"""Test de fumée du parcours administration : login, création, mise à jour.

Vérifie que l'écran admin React pourra réellement piloter les demandes.
"""
from __future__ import annotations

import json
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kim_backend.settings")
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.test import Client  # noqa: E402

from core.models import Request  # noqa: E402


def main() -> int:
    user, created = get_user_model().objects.get_or_create(
        username="admin-smoke", defaults={"is_staff": True}
    )
    if created:
        user.set_password("motdepasse-smoke-42")
        user.save()

    client = Client()
    steps = []

    login = client.post(
        "/api/admin/login",
        data=json.dumps({"username": "admin-smoke", "password": "motdepasse-smoke-42"}),
        content_type="application/json",
    )
    token = login.json().get("token") if login.status_code == 200 else None
    steps.append(("login", login.status_code, bool(token)))

    unauthorized = client.get("/api/admin/overview")
    steps.append(("overview sans jeton refuse", unauthorized.status_code, unauthorized.status_code == 401))

    bad = client.get("/api/admin/overview", headers={"Authorization": "Bearer faux-jeton"})
    steps.append(("overview jeton invalide refuse", bad.status_code, bad.status_code == 401))

    headers = {"Authorization": f"Bearer {token}"}
    created_request = client.post(
        "/api/requests",
        data=json.dumps(
            {
                "type": "room",
                "payload": {"full_name": "Awa N'Guessan", "date": "2026-12-01", "people": "30"},
                "channel": "whatsapp",
                "phone": "2250700000001",
            }
        ),
        content_type="application/json",
    )
    request_id = created_request.json().get("id") if created_request.status_code == 201 else None
    steps.append(("demande creee en attente", created_request.status_code, created_request.json().get("status") == "PENDING"))

    overview = client.get("/api/admin/overview", headers=headers)
    total = overview.json().get("total_requests") if overview.status_code == 200 else -1
    steps.append(("overview liste les demandes", overview.status_code, total >= 1))

    updated = client.post(
        f"/api/admin/requests/{request_id}",
        data=json.dumps({"status": "IN_REVIEW", "admin_note": "Prise en charge"}),
        content_type="application/json",
        headers=headers,
    )
    steps.append(("statut mis a jour", updated.status_code, updated.json().get("status") == "IN_REVIEW"))

    final = client.post(
        f"/api/admin/requests/{request_id}",
        data=json.dumps({"status": "APPROVED", "admin_note": "Valide"}),
        content_type="application/json",
        headers=headers,
    )
    steps.append(("demande validee", final.status_code, final.json().get("status") == "APPROVED"))

    rejected = client.post(
        f"/api/admin/requests/{request_id}",
        data=json.dumps({"status": "INVENTE"}),
        content_type="application/json",
        headers=headers,
    )
    steps.append(("statut invalide refuse", rejected.status_code, rejected.status_code == 400))

    listing = client.get("/api/admin/requests?status=APPROVED", headers=headers)
    steps.append(("filtre par statut", listing.status_code, isinstance(listing.json(), list)))

    conversations = client.get("/api/admin/conversations", headers=headers)
    steps.append(("conversations listees", conversations.status_code, isinstance(conversations.json(), list)))

    print()
    ok = True
    for label, status, passed in steps:
        flag = "OK " if passed else "ECHEC"
        print(f"[{flag}] {label} (HTTP {status})")
        ok = ok and passed

    persisted = Request.objects.get(id=request_id).status if request_id else ""
    print(f"\nSTATUT EN BASE : {persisted}")
    print("RESULTAT :", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
