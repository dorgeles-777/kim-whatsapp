"""Envoi des réponses par l'API WhatsApp Cloud de Meta."""
from __future__ import annotations

import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)


class WhatsAppError(RuntimeError):
    """Erreur d'envoi contrôlée."""


class WhatsAppClient:
    def __init__(self, token: str | None = None, phone_number_id: str | None = None) -> None:
        self.token = token if token is not None else settings.META_WHATSAPP_TOKEN
        self.phone_number_id = phone_number_id or settings.META_PHONE_NUMBER_ID
        self.graph_version = settings.META_GRAPH_VERSION

    @property
    def configured(self) -> bool:
        return bool(self.token and self.phone_number_id)

    def send_text(self, to: str, text: str) -> dict:
        if not self.configured:
            raise WhatsAppError("META_WHATSAPP_TOKEN ou META_PHONE_NUMBER_ID absent")
        if not to:
            raise WhatsAppError("Numéro destinataire absent")

        url = (
            f"https://graph.facebook.com/{self.graph_version}/"
            f"{self.phone_number_id}/messages"
        )
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            logger.error("Meta HTTP %s", exc.response.status_code)
            raise WhatsAppError(f"Meta a renvoyé {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            logger.error("Meta inaccessible : %s", exc)
            raise WhatsAppError("API Meta injoignable") from exc
