"""Tests du moteur de réponse : intention, sources, repli, règles métier."""
from __future__ import annotations

import pytest
from django.test import Client, override_settings

from assistant.knowledge import search
from assistant.service import detect_intent, handle_message
from core.models import Activity, KnowledgeDocument, Message, Room

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalogue():
    Activity.objects.create(
        id="ACT-01",
        name="Taekwondo débutant",
        category="Sport",
        eligibility="8–14 ans",
        description="Initiation aux techniques fondamentales du taekwondo.",
        places=4,
    )
    Room.objects.create(
        id="R-01", name="Salle polyvalente", capacity=80, equipment="Projecteur, sonorisation"
    )
    KnowledgeDocument.objects.create(
        slug="fiche-centre",
        title="Fiche pratique du Centre",
        source_url="https://www.cscticao.ci/",
        content=(
            "Le Centre est situé à Abidjan-Cocody, derrière le lycée technique, quartier Ancien "
            "Washington. Contact : +225 27 22 22 27 07 et info@cscticao.ci."
        ),
        status=KnowledgeDocument.APPROVED,
    )


class TestIntentDetection:
    @pytest.mark.parametrize(
        "message,expected",
        [
            ("Comment faire une demande de partenariat ?", "partnership"),
            ("Je veux réserver une salle pour 30 personnes", "room"),
            ("Je souhaite m'inscrire à l'atelier Python", "activity"),
            ("Quel est le numéro de contact ?", "contact"),
            ("Quels sont les horaires du gymnase ?", "info"),
            ("Bonjour, une question bizarre", "other"),
        ],
    )
    def test_intent_is_detected(self, message, expected):
        assert detect_intent(message) == expected

    def test_precise_keyword_wins_over_generic_one(self):
        # « atelier » (salle, générique) ne doit pas écraser « inscrire » (activité).
        assert detect_intent("Je m'inscris à l'atelier de danse") == "activity"
        assert detect_intent("Je veux réserver un atelier") == "room"


class TestKnowledgeSearch:
    def test_approved_document_is_found(self, catalogue):
        passages = search("adresse du centre")
        assert passages
        assert passages[0].slug == "fiche-centre"

    def test_draft_document_is_never_searchable(self, catalogue):
        KnowledgeDocument.objects.filter(slug="fiche-centre").update(status=KnowledgeDocument.DRAFT)
        assert search("adresse du centre") == []

    def test_empty_query_returns_nothing(self, catalogue):
        assert search("   ") == []


class TestHandleMessage:
    def test_reply_is_returned_with_sources(self, catalogue):
        answer = handle_message("Où est situé le Centre ?", session_id="s1")
        assert answer.reply
        assert answer.intent == "info"
        assert answer.sources

    def test_messages_are_persisted_for_admin(self, catalogue):
        handle_message("Quelles activités proposez-vous ?", session_id="s2")
        assert Message.objects.filter(session_id="s2", role="user").count() == 1
        assert Message.objects.filter(session_id="s2", role="assistant").count() == 1

    @override_settings(OPENROUTER_API_KEY="")
    def test_falls_back_without_openrouter_key(self, catalogue):
        answer = handle_message("Où est le Centre ?", session_id="s3")
        assert answer.provider == "local-fallback"
        assert answer.reply

    def test_unknown_question_offers_human_relay(self, catalogue):
        answer = handle_message("xyzzy plugh", session_id="s4")
        assert answer.needs_human is True
        assert "équipe" in answer.reply.lower() or "source" in answer.reply.lower()

    def test_room_intent_never_confirms_availability(self, catalogue):
        answer = handle_message("Je veux réserver la salle polyvalente demain", session_id="s5")
        assert answer.intent == "room"
        reply = answer.reply.lower()
        # KIM ne doit jamais annoncer une réservation comme acquise.
        for forbidden in ("c'est réservé", "réservation confirmée", "votre salle est réservée"):
            assert forbidden not in reply

    def test_guided_flow_asks_first_missing_field(self, catalogue):
        answer = handle_message("Je veux réserver une salle", session_id="s6")
        assert answer.intent == "room"
        assert answer.session_state.get("step") == "collect_room"
        assert answer.reply.endswith("?")
