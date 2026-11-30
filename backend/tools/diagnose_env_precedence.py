"""Diagnostic : precedence entre variable d'environnement et .env."""
import os
import subprocess
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = (
    "import os, django;"
    "os.environ.setdefault('DJANGO_SETTINGS_MODULE','kim_backend.settings');"
    "django.setup();"
    "from django.conf import settings;"
    "print('META_VERIFY_TOKEN =', repr(settings.META_VERIFY_TOKEN));"
    "print('META_APP_SECRET   =', repr(settings.META_APP_SECRET))"
)

print("=== SANS variable d'environnement ===")
result = subprocess.run([sys.executable, "-c", SCRIPT], cwd=BACKEND_DIR, capture_output=True, text=True, timeout=60)
print(result.stdout.strip() or result.stderr.strip()[-300:])

print("\n=== AVEC variable d'environnement (préfixe shell) ===")
result = subprocess.run(
    [sys.executable, "-c", SCRIPT],
    cwd=BACKEND_DIR,
    capture_output=True,
    text=True,
    timeout=60,
    env={**os.environ, "META_VERIFY_TOKEN": "verify-local", "META_APP_SECRET": "secret-local"},
)
print(result.stdout.strip() or result.stderr.strip()[-300:])

print("\n=== .env : lignes META ===")
with open(os.path.join(BACKEND_DIR, ".env"), encoding="utf-8") as handle:
    for line in handle:
        if line.strip().startswith("META_"):
            print("  ", line.rstrip())
