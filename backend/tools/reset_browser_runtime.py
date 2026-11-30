"""Libère les fichiers de verrou du runtime browser-harness.

Le daemon reste parfois bloqué (fichier .port ouvert par un processus mort),
ce qui empêche toute nouvelle session navigateur.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

RUNTIME_DIR = os.path.join(os.path.expanduser("~"), ".config", "browser-harness", "runtime")


def main() -> int:
    if not os.path.isdir(RUNTIME_DIR):
        print("Aucun runtime browser-harness à nettoyer.")
        return 0

    # Arrêt des daemons résiduels.
    for pattern in ("browser-harness", "browser_use", "browseruse"):
        subprocess.run(["taskkill", "/F", "/IM", f"{pattern}.exe"], capture_output=True)

    removed = 0
    for entry in sorted(os.listdir(RUNTIME_DIR)):
        path = os.path.join(RUNTIME_DIR, entry)
        try:
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=False)
            else:
                os.remove(path)
            removed += 1
        except PermissionError:
            print(f"  Verrouillé, ignoré : {entry}")
        except OSError as exc:
            print(f"  Impossible à supprimer {entry} : {exc}")

    print(f"Nettoyage terminé : {removed} élément(s) traité(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
