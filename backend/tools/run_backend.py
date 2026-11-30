"""Lance le backend Django en arrière-plan avec des variables Meta locales.

Ce wrapper existe parce que le préfixe shell (`VAR=value command`) n'est pas
transmis de façon fiable aux processus lancés en arrière-plan sur Windows.
"""
from __future__ import annotations

import os
import subprocess
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

environment = {**os.environ}
environment["META_APP_SECRET"] = "secret-local"
environment["META_VERIFY_TOKEN"] = "verify-local"
environment.setdefault("PYTHONUNBUFFERED", "1")

process = subprocess.Popen(
    [sys.executable, "manage.py", "runserver", "8000", "--noreload"],
    cwd=BACKEND_DIR,
    env=environment,
)
print(f"Backend démarré (pid={process.pid}) sur http://127.0.0.1:8000")
try:
    process.wait()
except KeyboardInterrupt:
    process.terminate()
