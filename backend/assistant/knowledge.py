"""Recherche documentaire (RAG) sur le corpus approuvé.

La première version utilise une recherche lexicale pondérée, exécutable sur
SQLite comme sur Postgres. Le point d'entrée (`search`) est volontairement
stable : le passage à pgvector ou à une table d'embeddings se fait derrière
cette fonction, sans toucher à l'orchestrateur.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from django.db.models import Q

from core.models import KnowledgeDocument

WORD_RE = re.compile(r"[\wÀ-ÿ']+", re.UNICODE)

STOPWORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "est", "sont",
    "je", "tu", "vous", "il", "elle", "nous", "vous", "ils", "elles", "pour", "par",
    "sur", "dans", "avec", "sans", "plus", "mon", "ma", "mes", "ton", "ta", "tes",
    "son", "sa", "ses", "notre", "nos", "votre", "vos", "leur", "leurs", "que",
    "qui", "quoi", "comment", "où", "au", "aux", "a", "à", "y", "en", "ce", "cette",
    "the", "and", "of", "to", "in", "is", "are", "what", "how", "do", "can", "you",
}


@dataclass
class Passage:
    title: str
    slug: str
    source_url: str
    excerpt: str
    score: float

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "slug": self.slug,
            "source_url": self.source_url,
            "excerpt": self.excerpt,
            "score": round(self.score, 3),
        }


def tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text) if w.lower() not in STOPWORDS and len(w) > 2]


def _score(document: KnowledgeDocument, tokens: list[str]) -> tuple[float, str]:
    body = document.content.lower()
    title = document.title.lower()
    score = 0.0
    for token in tokens:
        score += body.count(token)
        if token in title:
            score += 3
    if score <= 0:
        return 0.0, ""
    position = min((body.find(token) for token in tokens if body.find(token) >= 0), default=0)
    start = max(0, position - 120)
    excerpt = document.content[start : start + 480].strip()
    return score, excerpt


def search(query: str, limit: int = 4) -> list[Passage]:
    """Retourne les passages approuvés les plus proches de la question."""
    tokens = tokenize(query)
    if not tokens:
        return []

    candidates = KnowledgeDocument.objects.filter(status=KnowledgeDocument.APPROVED)
    scored: list[Passage] = []
    for document in candidates:
        score, excerpt = _score(document, tokens)
        if score > 0:
            scored.append(
                Passage(
                    title=document.title,
                    slug=document.slug,
                    source_url=document.source_url,
                    excerpt=excerpt,
                    score=score,
                )
            )
    scored.sort(key=lambda p: p.score, reverse=True)
    return scored[:limit]


def corpus_summary() -> dict:
    """État du corpus, exposé à l'admin et à la route /api/version."""
    total = KnowledgeDocument.objects.count()
    approved = KnowledgeDocument.objects.filter(status=KnowledgeDocument.APPROVED).count()
    return {"documents": total, "approved": approved, "pending": total - approved}
