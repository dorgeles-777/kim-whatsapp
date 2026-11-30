"""Tests du client OpenRouter (transport HTTP simulé)."""
from __future__ import annotations

import httpx
import pytest

from assistant.openrouter import LLMError, OpenRouterClient


class _Transport(httpx.MockTransport):
    def __init__(self, handler):
        self.handler = handler

    def handle_request(self, request):
        return self.handler(request)


@pytest.fixture
def patched_httpx(monkeypatch):
    def apply(handler):
        original_init = httpx.Client.__init__

        def fake_init(self, *args, **kwargs):
            kwargs["transport"] = _Transport(handler)
            original_init(self, *args, **kwargs)

        monkeypatch.setattr(httpx.Client, "__init__", fake_init)

    return apply


def test_missing_key_raises_controlled_error():
    client = OpenRouterClient(api_key="")
    with pytest.raises(LLMError):
        client.complete([{"role": "user", "content": "salut"}])


def test_successful_completion_returns_content(patched_httpx):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["Authorization"] == "Bearer cle-test"
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-2.0-flash-001",
                "choices": [{"message": {"content": "Bonjour du Centre."}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 8},
            },
        )

    patched_httpx(handler)
    client = OpenRouterClient(api_key="cle-test")
    response = client.complete([{"role": "user", "content": "salut"}])
    assert response.content == "Bonjour du Centre."
    assert response.prompt_tokens == 12


def test_http_error_becomes_controlled_error(patched_httpx):
    patched_httpx(lambda request: httpx.Response(401, json={"error": "invalid"}))
    client = OpenRouterClient(api_key="cle-test")
    with pytest.raises(LLMError):
        client.complete([{"role": "user", "content": "salut"}])


def test_malformed_payload_becomes_controlled_error(patched_httpx):
    patched_httpx(lambda request: httpx.Response(200, json={"unexpected": True}))
    client = OpenRouterClient(api_key="cle-test")
    with pytest.raises(LLMError):
        client.complete([{"role": "user", "content": "salut"}])
