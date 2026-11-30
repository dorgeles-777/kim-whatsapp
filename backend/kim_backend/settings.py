"""Configuration Django pour KIM — assistant WhatsApp du CSCTICAO.

Cible de déploiement : Render (web service). Les secrets arrivent par variables
d'environnement ; aucun secret n'est versionné.
"""
from __future__ import annotations

import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Le .env local fournit des valeurs par défaut, mais il ne doit jamais
# écraser une variable déjà présente dans l'environnement : c'est ainsi que
# Render, la CI et les tests peuvent forcer une configuration ponctuelle.
# KIM_DISABLE_DOTENV=1 neutralise complètement le .env (utilisé par les
# tests de configuration de production).
if not os.environ.get("KIM_DISABLE_DOTENV"):
    load_dotenv(BASE_DIR / ".env", override=False)


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = os.environ.get("SECRET_KEY", "dev-insecure-key-change-me-in-production")
# Par défaut on est en développement local : la redirection HTTPS ne s'active
# que si DEBUG=false, ce que fait Render via render.yaml. Un .env.local copié
# depuis .env.example garde donc l'application utilisable sur 127.0.0.1.
DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

# --- HTTPS et en-têtes de sécurité ----------------------------------------
# En production, Render termine le TLS et transmet l'original via
# X-Forwarded-Proto. Django doit alors rediriger le HTTP vers le HTTPS et
# poser des cookies « secure only ». En local (DEBUG), ces règles sont
# désactivées : le navigateur parle HTTP en clair à 127.0.0.1, ce qui reste
# acceptable car le trafic ne quitte jamais la machine.
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"
    CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "assistant",
    "whatsapp",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "kim_backend.urls"
WSGI_APPLICATION = "kim_backend.wsgi.application"
ASGI_APPLICATION = "kim_backend.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Base de données -------------------------------------------------------
# En production : DATABASE_URL pointe vers le pooler Postgres de Supabase.
# En local sans configuration : SQLite, pour que le projet démarre seul.
DATABASE_URL = os.environ.get("DATABASE_URL", "")
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            conn_health_checks=True,
            ssl_require=os.environ.get("DATABASE_SSL_REQUIRE", "").lower() in {"1", "true", "yes"},
        )
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Abidjan"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- API et sécurité -------------------------------------------------------
API_TOKEN_TTL_HOURS = int(os.environ.get("ADMIN_API_TOKEN_TTL_HOURS", "12"))

# --- Supabase --------------------------------------------------------------
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")

# --- OpenRouter (le moteur qui écrit) --------------------------------------
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.0-flash-001")
OPENROUTER_SITE_URL = os.environ.get("OPENROUTER_SITE_URL", "https://www.cscticao.ci/")
OPENROUTER_APP_TITLE = os.environ.get("OPENROUTER_APP_TITLE", "KIM — CSCTICAO")

# --- Meta WhatsApp Cloud API ----------------------------------------------
META_GRAPH_VERSION = os.environ.get("META_GRAPH_VERSION", "v21.0")
META_WHATSAPP_TOKEN = os.environ.get("META_WHATSAPP_TOKEN", "")
META_PHONE_NUMBER_ID = os.environ.get("META_PHONE_NUMBER_ID", "")
META_VERIFY_TOKEN = os.environ.get("META_VERIFY_TOKEN", "")
META_APP_SECRET = os.environ.get("META_APP_SECRET", "")

# --- Logfire (le suivi) ----------------------------------------------------
LOGFIRE_TOKEN = os.environ.get("LOGFIRE_TOKEN", "")
LOGFIRE_SERVICE_NAME = os.environ.get("LOGFIRE_SERVICE_NAME", "kim-backend")
LOGFIRE_ENVIRONMENT = os.environ.get("LOGFIRE_ENVIRONMENT", "development")

# --- CORS ------------------------------------------------------------------
# Autorise l'écran admin React (hébergé sur Render) à appeler l'API.
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "{levelname} {name} {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
