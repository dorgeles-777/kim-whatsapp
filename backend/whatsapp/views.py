"""Vues du webhook WhatsApp.

Deux routes, conformes à ce qu'exige Meta :
- `GET  /webhook/whatsapp`  : vérification du endpoint (hub.challenge).
- `POST /webhook/whatsapp`  : réception des messages, signature vérifiée.
"""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from whatsapp.processing import extract_messages, process_inbound
from whatsapp.signature import verify_signature

logger = logging.getLogger(__name__)


def verify(request: HttpRequest) -> HttpResponse:
    """Meta appelle cette route une fois pour valider l'URL du webhook."""
    mode = request.GET.get("hub.mode")
    token = request.GET.get("hub.verify_token")
    challenge = request.GET.get("hub.challenge", "")

    if mode == "subscribe" and token and token == settings.META_VERIFY_TOKEN:
        return HttpResponse(challenge, content_type="text/plain")
    logger.warning("Vérification du webhook refusée (mode=%s)", mode)
    return HttpResponse("Verification token mismatch", status=403, content_type="text/plain")


@csrf_exempt
def receive(request: HttpRequest) -> JsonResponse:
    """Reçoit les notifications Meta, traite les messages et répond 200."""
    raw_body = request.body
    signature = request.headers.get("X-Hub-Signature-256", "")

    if not verify_signature(raw_body, signature, settings.META_APP_SECRET):
        logger.warning("Webhook WhatsApp : signature invalide, requête ignorée.")
        return JsonResponse({"status": "forbidden"}, status=403)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"status": "bad_request"}, status=400)

    processed = 0
    for inbound in extract_messages(payload):
        try:
            process_inbound(inbound)
            processed += 1
        except Exception:  # pragma: no cover - garde-fou production
            logger.exception("Traitement du message WhatsApp %s en échec", inbound.message_id)

    return JsonResponse({"status": "ok", "processed": processed})


@csrf_exempt
def webhook(request: HttpRequest):
    """Point d'entrée unique : GET pour la vérification, POST pour les messages.

    Meta appelle la même URL pour les deux étapes, d'où ce dispatch sur la
    méthode HTTP plutôt que deux routes distinctes.
    """
    if request.method == "GET":
        return verify(request)
    if request.method == "POST":
        return receive(request)
    return HttpResponse(status=405)
