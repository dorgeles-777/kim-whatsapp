"""Orchestrateur : c'est ici que le backend « joue son rôle de chef d'orchestre ».

Chaîne de traitement d'un message :
    message → détection d'intention → récupération documentaire (RAG)
            → construction du contexte → OpenRouter (ou repli local)
            → mémoire de session → réponse structurée
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction

from assistant.knowledge import Passage, corpus_summary, search
from assistant.openrouter import LLMError, OpenRouterClient
from assistant.prompts import GUIDED_FLOWS, INTENT_LABELS, INTENT_RULES, SYSTEM_PROMPT
from core.models import Activity, Conversation, KnowledgeDocument, Message, Room

logger = logging.getLogger(__name__)


@dataclass
class Answer:
    reply: str
    intent: str
    sources: list[str] = field(default_factory=list)
    needs_human: bool = False
    session_state: dict = field(default_factory=dict)
    provider: str = "fallback"

    def as_dict(self) -> dict:
        return {
            "reply": self.reply,
            "intent": self.intent,
            "sources": self.sources,
            "needs_human": self.needs_human,
            "session_state": self.session_state,
            "provider": self.provider,
        }


def detect_intent(message: str) -> str:
    """Détecte l'intention par score pondéré.

    Un simple « premier mot-clé trouvé » ne suffit pas : « Je souhaite m'inscrire
    à l'atelier Python » contient « atelier » (salle) et « inscrire » (activité).
    Chaque correspondance vaut le nombre de caractères du mot-clé, donc un
    terme précis l'emporte sur un terme générique ; à égalité, l'ordre des
    règles dans INTENT_RULES tranche.
    """
    lowered = message.lower()
    best_intent = "other"
    best_score = 0
    for intent, keywords in INTENT_RULES:
        score = sum(len(keyword) for keyword in keywords if keyword in lowered)
        if score > best_score:
            best_score = score
            best_intent = intent
    return best_intent


def _catalogue_context() -> dict:
    activities = list(
        Activity.objects.filter(active=True).values("id", "name", "category", "eligibility", "description", "places")
    )
    rooms = list(Room.objects.filter(active=True).values("id", "name", "capacity", "equipment"))
    return {"activites": activities, "salles": rooms}


def _build_context(message: str, passages: list[Passage]) -> dict:
    return {
        "catalogue": _catalogue_context(),
        "documents": [p.as_dict() for p in passages],
        "source_principe": "Site officiel du CSCTICAO — https://www.cscticao.ci/",
    }


def _fallback_reply(message: str, intent: str, passages: list[Passage], context: dict) -> Answer:
    """Réponse locale, sans invention, quand OpenRouter est indisponible."""
    sources = [p.source_url or p.title for p in passages]
    catalogue = context["catalogue"]

    if passages:
        body = passages[0].excerpt
        reply = f"{body}\n\nCette information provient d'une source vérifiée du Centre."
        return Answer(reply=reply, intent=intent, sources=sources, provider="local-fallback")

    if intent == "room":
        rooms = catalogue["salles"]
        listing = " ; ".join(f"{r['name']} ({r['capacity']} places)" for r in rooms) or "aucune salle en base"
        reply = (
            f"Voici les espaces dont je dispose : {listing}. "
            "Je peux préparer votre demande de salle, mais la disponibilité doit être confirmée "
            "par l'équipe du Centre. Donnez-moi votre nom et la date souhaitée pour commencer."
        )
        return Answer(reply=reply, intent=intent, sources=[], provider="local-fallback")

    if intent == "activity":
        activities = catalogue["activites"]
        listing = " ; ".join(f"{a['name']} ({a['category']})" for a in activities) or "aucune activité en base"
        reply = (
            f"Voici le catalogue chargé : {listing}. "
            "Je peux préparer une pré-inscription. La confirmation reviendra de l'équipe du Centre. "
            "Quel est votre nom complet ?"
        )
        return Answer(reply=reply, intent=intent, sources=[], provider="local-fallback")

    if intent == "partnership":
        reply = (
            "Je peux préparer votre proposition de partenariat. Pour cela, j'ai besoin du nom de votre "
            "organisation, du type de partenariat envisagé, de votre adresse professionnelle et d'un résumé "
            "du projet. Quelle est votre organisation ?"
        )
        return Answer(reply=reply, intent=intent, sources=[], provider="local-fallback")

    if intent == "contact":
        reply = (
            "L'accueil du Centre se joint au +225 27 22 22 27 07 et par courriel à info@cscticao.ci. "
            "Si vous préférez, je peux transmettre votre question à l'équipe."
        )
        return Answer(reply=reply, intent=intent, sources=["https://www.cscticao.ci/"], provider="local-fallback")

    reply = (
        "Je n'ai pas de source vérifiée pour cette information et je préfère ne pas vous donner "
        "une réponse incertaine. Je peux vous présenter les activités et les espaces du Centre, préparer "
        "une demande de salle ou une pré-inscription, ou transmettre votre question à l'équipe."
    )
    return Answer(reply=reply, intent=intent, sources=[], needs_human=True, provider="local-fallback")


def _next_guided_step(intent: str, state: dict) -> tuple[str, dict]:
    """Détermine la prochaine question d'un parcours guidé et l'état à conserver."""
    flow = GUIDED_FLOWS.get(intent)
    if not flow:
        return "", state
    collected = dict(state.get("collected") or {})
    for key, question in flow["fields"]:
        if not collected.get(key):
            new_state = {
                "step": flow["step"],
                "intent": intent,
                "collected": collected,
                "next_field": key,
            }
            return question, new_state
    new_state = {
        "step": "confirm",
        "intent": intent,
        "collected": collected,
        "next_field": None,
    }
    summary = ", ".join(f"{key} : {value}" for key, value in collected.items())
    return f"Voici ce que j'ai noté : {summary}. Confirmez-vous l'envoi de cette demande à l'équipe ?", new_state


def handle_message(message: str, session_id: str = "visitor", language: str = "fr", channel: str = "web") -> Answer:
    """Point d'entrée unique : utilisé par le webhook WhatsApp et par l'API."""
    message = (message or "").strip()
    conversation, _ = Conversation.objects.get_or_create(
        session_id=session_id,
        defaults={"channel": channel, "language": language},
    )
    if conversation.channel != channel:
        conversation.channel = channel
    if conversation.language != language:
        conversation.language = language

    intent = detect_intent(message)
    passages = search(message)
    context = _build_context(message, passages)

    guide_question, new_state = _next_guided_step(intent, conversation.state)
    if guide_question and intent in GUIDED_FLOWS:
        conversation.state = new_state
        conversation.touch()
        Message.objects.create(session_id=session_id, role="user", content=message, channel=channel)
        Message.objects.create(session_id=session_id, role="assistant", content=guide_question, channel=channel)
        return Answer(
            reply=guide_question,
            intent=intent,
            sources=[],
            session_state=new_state,
            provider="guided",
        )

    client = OpenRouterClient()
    provider = "openrouter"
    answer_text = ""
    try:
        if not client.configured:
            raise LLMError("OPENROUTER_API_KEY absent")
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "CONTEXTE :\n"
                    + json.dumps(context, ensure_ascii=False)
                    + "\n\nQUESTION :\n"
                    + message
                ),
            },
        ]
        completion = client.complete(messages)
        answer_text = completion.content
    except LLMError as exc:
        logger.warning("Repli local activé : %s", exc)
        provider = "local-fallback"
        answer_text = ""

    if answer_text:
        sources = [p.source_url or p.title for p in passages] or ["https://www.cscticao.ci/"]
        needs_human = intent in {"other"} and not passages
    else:
        fallback = _fallback_reply(message, intent, passages, context)
        answer_text = fallback.reply
        sources = fallback.sources
        needs_human = fallback.needs_human

    conversation.state = {"step": "idle", "intent": intent, "collected": (conversation.state or {}).get("collected", {})}
    conversation.touch()
    Message.objects.create(session_id=session_id, role="user", content=message, channel=channel)
    Message.objects.create(session_id=session_id, role="assistant", content=answer_text, channel=channel)

    return Answer(
        reply=answer_text,
        intent=intent,
        sources=sources,
        needs_human=needs_human,
        session_state=conversation.state,
        provider=provider,
    )


def version_info() -> dict:
    return {
        "service": "kim-backend",
        "model": settings.OPENROUTER_MODEL,
        "prompt_version": "1.0.0",
        "corpus": corpus_summary(),
        "approved_documents": KnowledgeDocument.objects.filter(status=KnowledgeDocument.APPROVED).count(),
    }
