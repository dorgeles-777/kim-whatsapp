"""Modèles du noyau KIM.

Le stockage passe par l'ORM Django. En production, `DATABASE_URL` pointe vers le
Postgres de Supabase ; en local, le projet retombe sur SQLite pour démarrer
sans aucune configuration.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Activity(TimestampedModel):
    """Catalogue des activités du Centre."""

    id = models.CharField(max_length=32, primary_key=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=80)
    eligibility = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    places = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "Activité"

    def __str__(self) -> str:
        return self.name


class Room(TimestampedModel):
    """Espaces réservables du Centre."""

    id = models.CharField(max_length=32, primary_key=True)
    name = models.CharField(max_length=200)
    capacity = models.PositiveIntegerField(default=0)
    equipment = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "Salle"

    def __str__(self) -> str:
        return self.name


class KnowledgeDocument(TimestampedModel):
    """Document approuvé par l'Institut, indexé pour la recherche (RAG).

    Seuls les documents au statut `approved` sont-upserted dans le corpus
    interrogeable par le moteur de réponse.
    """

    APPROVED = "approved"
    DRAFT = "draft"
    RETIRED = "retired"
    STATUS_CHOICES = [
        (APPROVED, "Approuvé"),
        (DRAFT, "En attente de validation"),
        (RETIRED, "Retiré"),
    ]

    slug = models.SlugField(max_length=200, unique=True)
    title = models.CharField(max_length=300)
    source_url = models.URLField(max_length=500, blank=True)
    content = models.TextField()
    language = models.CharField(max_length=10, default="fr")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)
    validated_by = models.CharField(max_length=200, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "Document"

    def __str__(self) -> str:
        return self.title

    @property
    def is_searchable(self) -> bool:
        return self.status == self.APPROVED


class Request(TimestampedModel):
    """Demande transmise par un utilisateur ou par l'admin."""

    ROOM = "room"
    ACTIVITY = "activity"
    PARTNERSHIP = "partnership"
    CONTACT = "contact"
    TYPE_CHOICES = [
        (ROOM, "Salle"),
        (ACTIVITY, "Activité"),
        (PARTNERSHIP, "Partenariat"),
        (CONTACT, "Contact"),
    ]

    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CONTACTED = "CONTACTED"
    STATUS_CHOICES = [
        (PENDING, "En attente"),
        (IN_REVIEW, "En cours"),
        (APPROVED, "Validée"),
        (REJECTED, "Refusée"),
        (CONTACTED, "Recontacté"),
    ]

    id = models.CharField(max_length=32, primary_key=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    admin_note = models.TextField(blank=True)
    channel = models.CharField(max_length=20, default="web")
    contact_phone = models.CharField(max_length=32, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Demande"

    def __str__(self) -> str:
        return f"{self.id} ({self.type})"

    @staticmethod
    def new_id() -> str:
        return "KIM-" + secrets.token_hex(4).upper()


class Conversation(TimestampedModel):
    """Mémoire de session : elle garde le fil du parcours en cours."""

    session_id = models.CharField(max_length=120, unique=True)
    channel = models.CharField(max_length=20, default="web")
    phone = models.CharField(max_length=32, blank=True)
    language = models.CharField(max_length=10, default="fr")
    state = models.JSONField(default=dict)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Conversation"

    def __str__(self) -> str:
        return self.session_id

    def touch(self) -> None:
        self.updated_at = timezone.now()
        if self.expires_at is None:
            self.expires_at = self.updated_at + timedelta(hours=24)
        self.save(update_fields=["updated_at", "expires_at"])


class Message(TimestampedModel):
    """Trace des échanges, utilisée par l'admin et l'évaluation."""

    session_id = models.CharField(max_length=120, db_index=True)
    role = models.CharField(max_length=20)
    content = models.TextField()
    channel = models.CharField(max_length=20, default="web")

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Message"

    def __str__(self) -> str:
        return f"{self.session_id} · {self.role}"


class ApiToken(TimestampedModel):
    """Jeton d'accès administration, stocké haché."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_tokens"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "Jeton API"

    def __str__(self) -> str:
        return f"token({self.user})"

    @staticmethod
    def hash(raw: str) -> str:
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, user) -> tuple["ApiToken", str]:
        raw = secrets.token_urlsafe(32)
        token = cls.objects.create(
            user=user,
            token_hash=cls.hash(raw),
            expires_at=timezone.now() + timedelta(hours=settings.API_TOKEN_TTL_HOURS),
        )
        return token, raw

    def is_valid(self) -> bool:
        return self.expires_at > timezone.now()
