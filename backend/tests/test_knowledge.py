"""Tests de la recherche documentaire et de l'indexation."""
from __future__ import annotations

import pytest

from assistant.knowledge import corpus_summary, search, tokenize
from core.models import KnowledgeDocument

pytestmark = pytest.mark.django_db


class TestTokenizer:
    def test_removes_stopwords(self):
        assert "le" not in tokenize("Le Centre est ouvert")

    def test_keeps_content_words(self):
        assert "centre" in tokenize("Le Centre est ouvert")

    def test_handles_accents_and_case(self):
        assert "bibliothèque" in tokenize("La Bibliothèque est ouverte")

    def test_empty_text_gives_empty_list(self):
        assert tokenize("   ") == []


class TestCorpusSummary:
    def test_counts_approved_and_pending(self):
        KnowledgeDocument.objects.create(
            slug="a", title="A", content="x", status=KnowledgeDocument.APPROVED
        )
        KnowledgeDocument.objects.create(
            slug="b", title="B", content="y", status=KnowledgeDocument.DRAFT
        )
        summary = corpus_summary()
        assert summary["documents"] == 2
        assert summary["approved"] == 1
        assert summary["pending"] == 1


class TestSearchRanking:
    def test_most_relevant_document_comes_first(self):
        KnowledgeDocument.objects.create(
            slug="gymnase",
            title="Le gymnase",
            source_url="https://www.cscticao.ci/gym",
            content="Le gymnase omnisport accueille des compétitions et des rencontres.",
            status=KnowledgeDocument.APPROVED,
        )
        KnowledgeDocument.objects.create(
            slug="biblio",
            title="La bibliothèque",
            source_url="https://www.cscticao.ci/biblio",
            content="La bibliothèque met à disposition des ouvrages et des postes de lecture.",
            status=KnowledgeDocument.APPROVED,
        )
        passages = search("combien de places dans le gymnase")
        assert passages[0].slug == "gymnase"

    def test_retired_document_is_excluded(self):
        KnowledgeDocument.objects.create(
            slug="vieux",
            title="Ancienne info",
            content="Information périmée sur les horaires.",
            status=KnowledgeDocument.RETIRED,
        )
        assert search("horaires") == []

    def test_limit_is_respected(self):
        for index in range(6):
            KnowledgeDocument.objects.create(
                slug=f"doc-{index}",
                title=f"Document {index}",
                content="Salle polyvalente disponible pour les formations.",
                status=KnowledgeDocument.APPROVED,
            )
        assert len(search("salle polyvalente", limit=3)) == 3
