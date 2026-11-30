"""Observabilité Logfire.

Logfire n'est activé que si `LOGFIRE_TOKEN` est présent : en local, le projet
fonctionne sans compte, sans envoi de données vers un service tiers.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager

from django.conf import settings

logger = logging.getLogger(__name__)

_configured = False


def configure_logfire() -> bool:
    """Configure Logfire une seule fois. Retourne True si actif."""
    global _configured
    if _configured:
        return True
    if not settings.LOGFIRE_TOKEN:
        logger.info("LOGFIRE_TOKEN absent : observabilité désactivée.")
        return False
    try:
        import logfire

        logfire.configure(
            token=settings.LOGFIRE_TOKEN,
            service_name=settings.LOGFIRE_SERVICE_NAME,
            environment=settings.LOGFIRE_ENVIRONMENT,
            send_to_logfire="if-token-present",
        )
        logfire.instrument_httpx()
        _configured = True
        logger.info("Logfire actif sur le service %s.", settings.LOGFIRE_SERVICE_NAME)
        return True
    except Exception:  # pragma: no cover - garde-fou production
        logger.exception("Configuration Logfire impossible.")
        return False


@contextmanager
def span(name: str, **attributes):
    """Ouvre une trace si Logfire est actif, sinon un no-op silencieux."""
    if not _configured:
        yield None
        return
    import logfire

    with logfire.span(name, **attributes) as trace:
        yield trace
