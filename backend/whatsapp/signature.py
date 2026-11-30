"""Vérification de la signature des requêtes Meta.

Meta signe chaque notification webhook avec HMAC-SHA256 du corps brut de la
requête, en utilizing `X-Hub-Signature-256`. La vérification est obligatoire :
sans elle, n'importe qui pourrait injecter de faux messages dans KIM.
"""
from __future__ import annotations

import hashlib
import hmac


def compute_signature(raw_body: bytes, app_secret: str) -> str:
    """Retourne la signature attendue au format `sha256=<hex>`."""
    digest = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(raw_body: bytes, header_value: str, app_secret: str) -> bool:
    """Compare la signature reçue à celle calculée, en temps constant.

    Si `app_secret` est vide, la vérification échoue : on refuse par défaut
    plutôt que d'accepter un webhook non authentifié.
    """
    if not app_secret or not header_value:
        return False
    expected = compute_signature(raw_body, app_secret)
    return hmac.compare_digest(expected, header_value.strip())
