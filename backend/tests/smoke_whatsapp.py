"""Test de fumée complet du webhook Meta, avec une vraie signature HMAC.

Sert de vérification bout-en-bout : le serveur Django tourne réellement,
le webhook est appelé comme Meta le ferait, et la conversation doit
apparaître dans la base.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kim_backend.settings")
django.setup()

from django.test import Client  # noqa: E402

from core.models import Conversation, Message  # noqa: E402

APP_SECRET = "secret-smoke-test"
VERIFY_TOKEN = "verify-smoke"

from django.test import override_settings  # noqa: E402


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()


PAYLOAD = {
    "object": "whatsapp_business_account",
    "entry": [
        {
            "id": "12345",
            "changes": [
                {
                    "field": "messages",
                    "value": {
                        "messaging_product": "whatsapp",
                        "messages": [
                            {
                                "id": "wamid.smoke",
                                "from": "2250700000001",
                                "timestamp": "1764000000",
                                "type": "text",
                                "text": {"body": "Ou est le Centre ?"},
                            }
                        ],
                    },
                }
            ],
        }
    ],
}


def main() -> int:
    body = json.dumps(PAYLOAD).encode()
    client = Client()

    with override_settings(META_APP_SECRET=APP_SECRET, META_VERIFY_TOKEN=VERIFY_TOKEN):
        verify = client.get(
            "/webhook/whatsapp",
            {"hub.mode": "subscribe", "hub.verify_token": VERIFY_TOKEN, "hub.challenge": "CHAL_1158201444"},
        )
        print(f"GET  verification token valide   -> {verify.status_code} {verify.content.decode()}")

        bad_token = client.get(
            "/webhook/whatsapp",
            {"hub.mode": "subscribe", "hub.verify_token": "faux", "hub.challenge": "CHAL"},
        )
        print(f"GET  verification token invalide -> {bad_token.status_code}")

        good = client.post(
            "/webhook/whatsapp",
            data=body,
            content_type="application/json",
            headers={"X-Hub-Signature-256": sign(body)},
        )
        print(f"POST signature valide            -> {good.status_code} {good.content.decode()}")

        forged = client.post(
            "/webhook/whatsapp",
            data=body,
            content_type="application/json",
            headers={"X-Hub-Signature-256": "sha256=deadbeef"},
        )
        print(f"POST signature falsifiee         -> {forged.status_code}")

        unsigned = client.post("/webhook/whatsapp", data=body, content_type="application/json")
        print(f"POST sans signature               -> {unsigned.status_code}")

    conversations = list(Conversation.objects.values_list("session_id", flat=True))
    messages = list(Message.objects.values_list("role", flat=True))
    print(f"Conversations en base            -> {conversations}")
    print(f"Messages en base                 -> {messages}")

    expected = Conversation.objects.filter(session_id="wa:2250700000001").exists()
    assistant_reply = Message.objects.filter(session_id="wa:2250700000001", role="assistant").first()

    ok = (
        verify.status_code == 200
        and bad_token.status_code == 403
        and good.status_code == 200
        and forged.status_code == 403
        and unsigned.status_code == 403
        and expected
        and assistant_reply is not None
    )
    print("\nREPONSE KIM :", assistant_reply.content[:160] if assistant_reply else "(aucune)")
    print("RESULTAT :", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
