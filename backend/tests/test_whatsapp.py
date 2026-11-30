"""Tests du webhook WhatsApp Meta."""
from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from django.test import Client, override_settings

from core.models import Conversation, Message
from whatsapp.processing import extract_messages
from whatsapp.signature import compute_signature, verify_signature

APP_SECRET = "secret-test"

pytestmark = pytest.mark.django_db


def sign(body: bytes, secret: str = APP_SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def client():
    return Client()


def payload(sender="2250700000001", text="Bonjour", message_id="wamid.1"):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "12345",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": sender,
                                    "timestamp": "1764000000",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


class TestSignature:
    def test_compute_signature_matches_manual_hmac(self):
        body = b'{"hello":"world"}'
        expected = "sha256=" + hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
        assert compute_signature(body, APP_SECRET) == expected

    def test_valid_signature_is_accepted(self):
        body = b'{"hello":"world"}'
        assert verify_signature(body, sign(body), APP_SECRET) is True

    def test_tampered_body_is_rejected(self):
        body = b'{"hello":"world"}'
        assert verify_signature(b'{"hello":"mars"}', sign(body), APP_SECRET) is False

    def test_missing_secret_rejects_everything(self):
        body = b"{}"
        assert verify_signature(body, sign(body), "") is False

    def test_missing_header_is_rejected(self):
        assert verify_signature(b"{}", "", APP_SECRET) is False


class TestExtractMessages:
    def test_extracts_text_message(self):
        messages = extract_messages(payload())
        assert len(messages) == 1
        assert messages[0].sender == "2250700000001"
        assert messages[0].text == "Bonjour"
        assert messages[0].message_id == "wamid.1"

    def test_ignores_status_notifications(self):
        no_message = {
            "entry": [{"changes": [{"value": {"statuses": [{"id": "x", "status": "delivered"}]}}]}]
        }
        assert extract_messages(no_message) == []

    def test_ignores_non_text_messages(self):
        image_only = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {"id": "1", "from": "225", "type": "image", "image": {"id": "z"}}
                                ]
                            }
                        }
                    ]
                }
            ]
        }
        assert extract_messages(image_only) == []

    def test_empty_payload_yields_nothing(self):
        assert extract_messages({}) == []


class TestVerifyEndpoint:
    @override_settings(META_VERIFY_TOKEN="verify-me")
    def test_valid_challenge_is_echoed(self, client):
        response = client.get(
            "/webhook/whatsapp",
            {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "1158201444"},
        )
        assert response.status_code == 200
        assert response.content.decode() == "1158201444"

    @override_settings(META_VERIFY_TOKEN="verify-me")
    def test_wrong_token_is_refused(self, client):
        response = client.get(
            "/webhook/whatsapp",
            {"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "1158201444"},
        )
        assert response.status_code == 403


class TestReceiveEndpoint:
    @override_settings(META_APP_SECRET=APP_SECRET, META_WHATSAPP_TOKEN="", META_PHONE_NUMBER_ID="")
    def test_valid_signature_is_accepted_and_message_recorded(self, client):
        body = json.dumps(payload()).encode()
        response = client.post(
            "/webhook/whatsapp", data=body, content_type="application/json", headers={"X-Hub-Signature-256": sign(body)}
        )
        assert response.status_code == 200
        assert response.json()["processed"] == 1
        assert Conversation.objects.filter(session_id="wa:2250700000001").exists()
        assert Message.objects.filter(session_id="wa:2250700000001", role="user").exists()

    @override_settings(META_APP_SECRET=APP_SECRET)
    def test_invalid_signature_is_rejected(self, client):
        body = json.dumps(payload()).encode()
        response = client.post(
            "/webhook/whatsapp", data=body, content_type="application/json", headers={"X-Hub-Signature-256": "sha256=bad"}
        )
        assert response.status_code == 403
        assert not Conversation.objects.exists()

    @override_settings(META_APP_SECRET=APP_SECRET)
    def test_missing_signature_is_rejected(self, client):
        body = json.dumps(payload()).encode()
        response = client.post("/webhook/whatsapp", data=body, content_type="application/json")
        assert response.status_code == 403

    @override_settings(META_APP_SECRET="")
    def test_unconfigured_secret_rejects_request(self, client):
        body = json.dumps(payload()).encode()
        response = client.post(
            "/webhook/whatsapp", data=body, content_type="application/json", headers={"X-Hub-Signature-256": sign(body)}
        )
        assert response.status_code == 403
