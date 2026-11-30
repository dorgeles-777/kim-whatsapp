"""Traitement des notifications WhatsApp et réponse à l'utilisateur."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from assistant.service import handle_message
from core.models import Conversation, Message
from whatsapp.client import WhatsAppClient, WhatsAppError

logger = logging.getLogger(__name__)


@dataclass
class InboundMessage:
    sender: str
    text: str
    message_id: str
    timestamp: str = ""


def extract_messages(payload: dict) -> list[InboundMessage]:
    """Parcourt la charge utile Meta et extrait les messages texte.

    Les statuts de livraison et les notifications non textuelles sont ignorés.
    """
    messages: list[InboundMessage] = []
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            value = change.get("value", {}) or {}
            for message in value.get("messages", []) or []:
                text = (message.get("text") or {}).get("body", "") or ""
                sender = message.get("from", "") or ""
                if not sender or not text:
                    continue
                messages.append(
                    InboundMessage(
                        sender=sender,
                        text=text.strip(),
                        message_id=message.get("id", "") or "",
                        timestamp=str(message.get("timestamp", "") or ""),
                    )
                )
    return messages


def _session_id(sender: str) -> str:
    return f"wa:{sender}"


def process_inbound(inbound: InboundMessage) -> str:
    """Répond à un message entrant et retourne la réponse envoyée."""
    session_id = _session_id(inbound.sender)
    Conversation.objects.get_or_create(
        session_id=session_id,
        defaults={"channel": "whatsapp", "phone": inbound.sender, "language": "fr"},
    )
    answer = handle_message(
        message=inbound.text,
        session_id=session_id,
        language="fr",
        channel="whatsapp",
    )
    Message.objects.create(
        session_id=session_id,
        role="assistant",
        content=answer.reply,
        channel="whatsapp",
    )
    client = WhatsAppClient()
    if not client.configured:
        logger.warning("Réponse non envoyée : configuration Meta absente.")
        return answer.reply
    try:
        client.send_text(inbound.sender, answer.reply)
    except WhatsAppError as exc:
        logger.error("Envoi WhatsApp impossible : %s", exc)
    return answer.reply
