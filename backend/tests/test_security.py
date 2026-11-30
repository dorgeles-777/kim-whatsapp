"""Tests des réglages de sécurité : HTTPS, cookies, en-têtes.

Ces tests vérifient que la configuration de production force HTTPS et
n'expose rien quand le mode développement est actif.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest
from django.conf import settings
from django.test import Client

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRODUCTION_KEYS = [
    "DEBUG",
    "SECURE_SSL_REDIRECT",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "SECURE_HSTS_SECONDS",
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    "SECURE_CONTENT_TYPE_NOSNIFF",
    "SECURE_REFERRER_POLICY",
    "X_FRAME_OPTIONS",
    "SECURE_PROXY_SSL_HEADER",
]


def load_settings(env: dict) -> dict:
    """Charge kim_backend.settings dans un interpréteur isolé et renvoie ses valeurs.

    Isoler le chargement évite de perturber la configuration Django du
    processus de test en cours. Les variables injectées sont purgées de
    l'environnement parent puis réinjectées : le .env local ne doit pas
    masquer la configuration de production que l'on veut vérifier.
    """
    script = (
        "import os, json, django;"
        # Le .env local est neutralisé : on veut tester exactement la
        # configuration de production, pas celle de la machine de dev.
        "os.environ['KIM_DISABLE_DOTENV']='1';"
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE','kim_backend.settings');"
        "django.setup();"
        "from django.conf import settings;"
        f"keys={PRODUCTION_KEYS!r};"
        "print(json.dumps({k: getattr(settings, k, None) for k in keys}))"
    )
    # Toutes les variables pilotant la sécurité sont purgées : le .env local
    # et l'environnement du poste ne doivent pas contaminer la vérification
    # de la configuration de production.
    security_vars = [
        "DEBUG",
        "SECURE_SSL_REDIRECT",
        "SECURE_HSTS_SECONDS",
        "SESSION_COOKIE_SECURE",
        "CSRF_COOKIE_SECURE",
        "SECURE_HSTS_INCLUDE_SUBDOMAINS",
        "SECURE_HSTS_PRELOAD",
        "SECURE_CONTENT_TYPE_NOSNIFF",
        "SECURE_REFERRER_POLICY",
        "X_FRAME_OPTIONS",
        "SECURE_PROXY_SSL_HEADER",
        "CSRF_TRUSTED_ORIGINS",
        "KIM_DISABLE_DOTENV",
    ]
    environment = {key: value for key, value in os.environ.items() if key not in security_vars}
    environment.update(env)
    environment["KIM_DISABLE_DOTENV"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=90,
        env=environment,
    )
    if result.returncode != 0:
        raise AssertionError(f"Chargement des settings impossible : {result.stderr[-400:]}")
    return json.loads(result.stdout.strip().splitlines()[-1])


class TestLocalDevelopment:
    def test_local_mode_does_not_force_ssl_redirect(self):
        values = load_settings({"DEBUG": "true"})
        assert values["SECURE_SSL_REDIRECT"] in (None, False)

    def test_local_mode_keeps_cookies_usable_over_http(self):
        values = load_settings({"DEBUG": "true"})
        assert values["SESSION_COOKIE_SECURE"] in (None, False)
        assert values["CSRF_COOKIE_SECURE"] in (None, False)

    def test_local_backend_is_not_listening_on_all_interfaces(self):
        assert "0.0.0.0" not in settings.ALLOWED_HOSTS


class TestProductionSettings:
    """Valide la configuration réellement déployée sur Render."""

    def test_production_forces_ssl_redirect(self):
        values = load_settings({"DEBUG": "false"})
        assert values["SECURE_SSL_REDIRECT"] is True

    def test_production_uses_secure_cookies(self):
        values = load_settings({"DEBUG": "false"})
        assert values["SESSION_COOKIE_SECURE"] is True
        assert values["CSRF_COOKIE_SECURE"] is True

    def test_production_sets_hsts(self):
        values = load_settings({"DEBUG": "false"})
        assert values["SECURE_HSTS_SECONDS"] > 0
        assert values["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is True

    def test_production_trusts_render_proxy_header(self):
        values = load_settings({"DEBUG": "false"})
        # Django normalise le couple en liste [header, valeur].
        assert values["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]

    def test_production_blocks_framing_and_sniffing(self):
        values = load_settings({"DEBUG": "false"})
        assert values["X_FRAME_OPTIONS"] == "DENY"
        assert values["SECURE_CONTENT_TYPE_NOSNIFF"] is True
        assert values["SECURE_REFERRER_POLICY"] == "same-origin"

    def test_ssl_redirect_can_be_disabled_explicitly(self):
        values = load_settings({"DEBUG": "false", "SECURE_SSL_REDIRECT": "false"})
        assert values["SECURE_SSL_REDIRECT"] is False

    def test_hsts_duration_is_configurable(self):
        values = load_settings({"DEBUG": "false", "SECURE_HSTS_SECONDS": "60"})
        assert values["SECURE_HSTS_SECONDS"] == 60


class TestSecurityHeaders:
    def test_x_frame_options_is_present(self):
        response = Client().get("/api/health")
        assert response.headers.get("X-Frame-Options") == "DENY"

    def test_content_type_nosniff_is_present(self):
        response = Client().get("/api/health")
        assert response.headers.get("X-Content-Type-Options") == "nosniff"

    def test_referrer_policy_is_present(self):
        response = Client().get("/api/health")
        assert response.headers.get("Referrer-Policy") == "same-origin"

    def test_health_does_not_leak_secrets(self):
        response = Client().get("/api/health")
        body = response.content.decode().lower()
        for leak in ("api_key", "password", "token", "secret"):
            assert leak not in body


class TestCorsRestriction:
    def test_unknown_origin_is_not_allowed(self):
        response = Client().get("/api/health", headers={"Origin": "https://attaquant.example"})
        assert "Access-Control-Allow-Origin" not in response.headers

    def test_allowed_origin_is_allowed(self):
        response = Client().get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
