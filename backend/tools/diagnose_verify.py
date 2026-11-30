"""Diagnostic : pourquoi la vérification du token échoue-t-elle ?

Teste la vue de vérification directement, sans passer par HTTP, puis
compare avec le comportement réel du serveur.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kim_backend.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.test import RequestFactory  # noqa: E402

print("META_VERIFY_TOKEN lu par Django =", repr(settings.META_VERIFY_TOKEN))

factory = RequestFactory()
request = factory.get(
    "/webhook/whatsapp",
    {"hub.mode": "subscribe", "hub.verify_token": "verify-local", "hub.challenge": "CHAL"},
)
from whatsapp import views  # noqa: E402

response = views.verify(request)
print("verify() direct ->", response.status_code, response.content.decode())

# Même appel avec le token réellement présent dans les settings
request2 = factory.get(
    "/webhook/whatsapp",
    {
        "hub.mode": "subscribe",
        "hub.verify_token": settings.META_VERIFY_TOKEN,
        "hub.challenge": "CHAL",
    },
)
response2 = views.verify(request2)
print("verify() avec token des settings ->", response2.status_code, response2.content.decode())
