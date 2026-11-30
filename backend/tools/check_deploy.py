"""Vérifie la configuration de production telle que Render la verra.

Lance `manage.py check --deploy` avec DEBUG=false, un SECRET_KEY solide et
sans .env local, puis affiche les avertissements restants.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

environment = {key: value for key, value in os.environ.items()}
environment.pop("DEBUG", None)
environment["DEBUG"] = "false"
environment["KIM_DISABLE_DOTENV"] = "1"
environment["SECRET_KEY"] = secrets.token_urlsafe(64)
environment["ALLOWED_HOSTS"] = "kim-backend.onrender.com"
environment["SECURE_SSL_REDIRECT"] = "true"

result = subprocess.run(
    [sys.executable, "manage.py", "check", "--deploy"],
    cwd=BACKEND_DIR,
    capture_output=True,
    text=True,
    timeout=120,
    env=environment,
)

print(result.stdout.strip())
if result.stderr.strip():
    print("--- STDERR ---")
    print(result.stderr.strip()[-800:])

warnings = result.stdout.count(": (security.W")
print(f"\nAvertissements de sécurité restants : {warnings}")
print("RESULTAT :", "OK" if warnings == 0 else "A CORRIGER")
raise SystemExit(0 if warnings == 0 else 1)
