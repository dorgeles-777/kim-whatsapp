"""Tests de l'API : catalogue, demandes, administration."""
from __future__ import annotations

import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.models import ApiToken, Request

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def admin_token():
    user = get_user_model().objects.create_user(username="admin", password="motdepasse-solide-42")
    _, raw = ApiToken.issue(user)
    return raw


def auth(raw: str) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {raw}"}


class TestHealth:
    def test_health_is_public(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_health_reports_storage_mode(self, client):
        payload = client.get("/api/health").json()
        assert payload["storage"] in {"sqlite", "supabase"}


class TestPublicApi:
    def test_activities_returns_list(self, client):
        response = client.get("/api/activities")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_chat_rejects_empty_message(self, client):
        response = client.post("/api/chat", data=json.dumps({"message": ""}), content_type="application/json")
        assert response.status_code == 400

    def test_chat_returns_structured_answer(self, client):
        response = client.post(
            "/api/chat",
            data=json.dumps({"message": "Bonjour", "session_id": "api-1"}),
            content_type="application/json",
        )
        assert response.status_code == 200
        body = response.json()
        assert set(["reply", "intent", "sources", "needs_human"]).issubset(body.keys())

    def test_request_is_created_pending(self, client):
        response = client.post(
            "/api/requests",
            data=json.dumps({"type": "room", "payload": {"full_name": "Awa"}}),
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["status"] == "PENDING"
        assert Request.objects.filter(id=response.json()["id"]).exists()

    def test_invalid_request_type_is_rejected(self, client):
        response = client.post(
            "/api/requests",
            data=json.dumps({"type": "pirate", "payload": {}}),
            content_type="application/json",
        )
        assert response.status_code == 400


class TestAdminApi:
    def test_login_returns_token(self, client):
        get_user_model().objects.create_user(username="admin", password="motdepasse-solide-42")
        response = client.post(
            "/api/admin/login",
            data=json.dumps({"username": "admin", "password": "motdepasse-solide-42"}),
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["token"]

    def test_login_rejects_bad_credentials(self, client):
        get_user_model().objects.create_user(username="admin", password="motdepasse-solide-42")
        response = client.post(
            "/api/admin/login",
            data=json.dumps({"username": "admin", "password": "faux"}),
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_overview_requires_token(self, client):
        assert client.get("/api/admin/overview").status_code == 401

    def test_overview_with_token(self, client, admin_token):
        response = client.get("/api/admin/overview", **auth(admin_token))
        assert response.status_code == 200
        assert "total_requests" in response.json()

    def test_invalid_token_is_rejected(self, client):
        response = client.get("/api/admin/overview", **auth("jeton-inexistant"))
        assert response.status_code == 401

    def test_admin_can_update_request_status(self, client, admin_token):
        instance = Request.objects.create(id="KIM-TEST01", type="room", payload={}, status=Request.PENDING)
        response = client.post(
            f"/api/admin/requests/{instance.id}",
            data=json.dumps({"status": "APPROVED", "admin_note": "OK"}),
            content_type="application/json",
            **auth(admin_token),
        )
        assert response.status_code == 200
        instance.refresh_from_db()
        assert instance.status == "APPROVED"

    def test_invalid_status_is_rejected(self, client, admin_token):
        instance = Request.objects.create(id="KIM-TEST02", type="room", payload={}, status=Request.PENDING)
        response = client.post(
            f"/api/admin/requests/{instance.id}",
            data=json.dumps({"status": "HORS_BARRE"}),
            content_type="application/json",
            **auth(admin_token),
        )
        assert response.status_code == 400

    def test_unknown_request_returns_404(self, client, admin_token):
        response = client.post(
            "/api/admin/requests/KIM-INTROUVABLE",
            data=json.dumps({"status": "APPROVED"}),
            content_type="application/json",
            **auth(admin_token),
        )
        assert response.status_code == 404
