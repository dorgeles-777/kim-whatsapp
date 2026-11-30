"""Diagnostic : état réel de la configuration au démarrage."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kim_backend.settings")

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env_path = os.path.join(backend_dir, ".env")

print("=== FICHIER .env ===")
if os.path.exists(env_path):
    with open(env_path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#") and "KEY" not in line.upper() and "PASSWORD" not in line.upper():
                print("  ", line)
    with open(env_path, encoding="utf-8") as handle:
        content = handle.read()
    for line in content.splitlines():
        if line.strip().startswith("DEBUG"):
            print("  -> ligne DEBUG brute :", repr(line))
else:
    print("   ABSENT")

print("\n=== ENVIRONNEMENT DU PROCESSUS ===")
print("  DEBUG dans os.environ :", repr(os.environ.get("DEBUG")))

import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402

print("\n=== SETTINGS CHARGES ===")
print("  DEBUG                 =", settings.DEBUG)
print("  SECURE_SSL_REDIRECT   =", getattr(settings, "SECURE_SSL_REDIRECT", "non défini"))
print("  SESSION_COOKIE_SECURE =", getattr(settings, "SESSION_COOKIE_SECURE", "non défini"))

import django.test.utils as test_utils  # noqa: E402

test_utils.setup_test_environment()
print("\n=== APRES setup_test_environment (comme sous pytest) ===")
print("  DEBUG                 =", settings.DEBUG)
print("  SECURE_SSL_REDIRECT   =", getattr(settings, "SECURE_SSL_REDIRECT", "non défini"))
