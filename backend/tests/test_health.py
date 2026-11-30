"""Tests des routes de version et de la sonde de disponibilité."""
from __future__ import annotations

import pytest
from django.test import Client, override_settings

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def test_version_exposes_model_and_corpus(client):
    response = client.get("/api/version")
    assert response.status_code == 200
    body = response.json()
    assert "model" in body
    assert "corpus" in body


@override_settings(OPENROUTER_API_KEY="cle", LOGFIRE_TOKEN="token", META_WHATSAPP_TOKEN="t")
def test_health_reflects_configuration(client):
    body = client.get("/api/health").json()
    assert body["ai"] == "openrouter"
    assert body["observability"] is True
    assert body["whatsapp"] is False


@override_settings(OPENROUTER_API_KEY="")
def test_health_reports_fallback_without_key(client):
    body = client.get("/api/health").json()
    assert body["ai"] == "fallback"
