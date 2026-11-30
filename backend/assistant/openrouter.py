"""Client OpenRouter — le moteur qui écrit.

OpenRouter expose une API compatible OpenAI (`/chat/completions`). Le client
utilise httpx et propage les erreurs de façon contrôlée : l'orchestrateur
retombe toujours sur une réponse locale plutôt que de laisser remonter une
exception jusqu'à l'utilisateur.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Erreur volontairement contrôlée, jamais exposée à l'utilisateur."""


def _ascii_header(value: str) -> str:
    """Les en-têtes HTTP ne tolèrent que l'ASCII.

    `X-Title` contient par défaut un tiret cadratin ; httpx refuse de l'envoyer
    tel quel. On translittère donc en remplaçant tout caractère non ASCII.
    """
    return value.encode("ascii", "replace").decode("ascii").replace("?", "-").strip()


@dataclass
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class OpenRouterClient:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.OPENROUTER_API_KEY
        self.model = model or settings.OPENROUTER_MODEL
        self.base_url = settings.OPENROUTER_BASE_URL.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def complete(self, messages: list[dict], temperature: float = 0.2, max_tokens: int = 900) -> LLMResponse:
        if not self.configured:
            raise LLMError("OPENROUTER_API_KEY absent")

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.OPENROUTER_SITE_URL,
            "X-Title": _ascii_header(settings.OPENROUTER_APP_TITLE),
        }
        try:
            with httpx.Client(timeout=httpx.Timeout(40.0, connect=10.0)) as client:
                response = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            logger.error("OpenRouter HTTP %s", exc.response.status_code)
            raise LLMError(f"OpenRouter a renvoyé {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            logger.error("OpenRouter inaccessible: %s", exc)
            raise LLMError("OpenRouter est injoignable") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Réponse OpenRouter malformée") from exc

        usage = data.get("usage") or {}
        return LLMResponse(
            content=(content or "").strip(),
            model=data.get("model", self.model),
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
        )
