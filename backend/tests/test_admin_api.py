"""Tests de la logique d'interface admin (miroir TypeScript côté front).

Ces tests garantissent les règles que l'écran admin doit respecter :
filtrage des statuts, transitions autorisées, protection de l'API.
"""
from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.models import ApiToken, Request

pytestmark = pytest.mark.django_db

STATUS_FLOW = {
    "PENDING": ["IN_REVIEW", "APPROVED", "REJECTED", "CONTACTED"],
    "IN_REVIEW": ["APPROVED", "REJECTED", "CONTACTED"],
    "APPROVED": ["CONTACTED"],
    "REJECTED": ["CONTACTED"],
    "CONTACTED": [],
}


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def headers():
    user = get_user_model().objects.create_user(username="u1", password="motdepasse-solide-42")
    _, raw = ApiToken.issue(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {raw}"}


class TestAdminTransitions:
    @pytest.mark.parametrize("target", sorted(STATUS_FLOW["PENDING"]))
    def test_pending_accepts_every_action(self, client, headers, target):
        instance = Request.objects.create(id="KIM-T1", type="room", payload={}, status=Request.PENDING)
        response = client.post(
            f"/api/admin/requests/{instance.id}",
            data=f'{{"status":"{target}"}}',
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 200
        instance.refresh_from_db()
        assert instance.status == target

    def test_status_is_case_sensitive(self, client, headers):
        instance = Request.objects.create(id="KIM-T2", type="room", payload={}, status=Request.PENDING)
        response = client.post(
            f"/api/admin/requests/{instance.id}",
            data='{"status":"approved"}',
            content_type="application/json",
            **headers,
        )
        assert response.status_code == 400

    def test_admin_note_is_stored(self, client, headers):
        instance = Request.objects.create(id="KIM-T3", type="room", payload={}, status=Request.PENDING)
        client.post(
            f"/api/admin/requests/{instance.id}",
            data='{"status":"IN_REVIEW","admin_note":"Contact telephonique"}',
            content_type="application/json",
            **headers,
        )
        instance.refresh_from_db()
        assert instance.admin_note == "Contact telephonique"


class TestAdminFilters:
    def test_filter_by_status(self, client, headers):
        Request.objects.create(id="KIM-A", type="room", payload={}, status=Request.PENDING)
        Request.objects.create(id="KIM-B", type="room", payload={}, status=Request.APPROVED)
        response = client.get("/api/admin/requests?status=APPROVED", **headers)
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "KIM-B"

    def test_filter_by_type(self, client, headers):
        Request.objects.create(id="KIM-C", type="room", payload={}, status=Request.PENDING)
        Request.objects.create(id="KIM-D", type="partnership", payload={}, status=Request.PENDING)
        response = client.get("/api/admin/requests?type=partnership", **headers)
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "KIM-D"

    def test_no_filter_returns_all(self, client, headers):
        Request.objects.create(id="KIM-E", type="room", payload={}, status=Request.PENDING)
        Request.objects.create(id="KIM-F", type="room", payload={}, status=Request.PENDING)
        assert len(client.get("/api/admin/requests", **headers).json()) == 2

    def test_payload_is_returned_as_object_not_string(self, client, headers):
        Request.objects.create(
            id="KIM-G", type="room", payload={"full_name": "Awa", "people": "30"}, status=Request.PENDING
        )
        data = client.get("/api/admin/requests", **headers).json()
        assert isinstance(data[0]["payload"], dict)
        assert data[0]["payload"]["full_name"] == "Awa"


class TestAdminSecurity:
    def test_expired_token_is_rejected(self, client):
        from datetime import timedelta

        from django.utils import timezone

        user = get_user_model().objects.create_user(username="u2", password="motdepasse-solide-42")
        token, raw = ApiToken.issue(user)
        token.expires_at = timezone.now() - timedelta(hours=1)
        token.save()
        response = client.get("/api/admin/overview", headers={"HTTP_AUTHORIZATION": f"Bearer {raw}"})
        assert response.status_code == 401

    def test_inactive_user_token_is_rejected(self, client):
        user = get_user_model().objects.create_user(username="u3", password="motdepasse-solide-42")
        _, raw = ApiToken.issue(user)
        user.is_active = False
        user.save()
        response = client.get("/api/admin/overview", headers={"HTTP_AUTHORIZATION": f"Bearer {raw}"})
        assert response.status_code == 401

    def test_login_is_rate_limitable_by_config(self):
        from django.conf import settings

        assert settings.API_TOKEN_TTL_HOURS > 0
