"""Copie la capture d'écran du tableau de bord admin dans le projet.

Usage : python tools/copy_screenshot.py "<chemin source>" "<chemin cible>"
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage : python tools/copy_screenshot.py <source> <cible>")
        return 2
    source = Path(sys.argv[1])
    target = Path(sys.argv[2])
    if not source.exists():
        print(f"Source introuvable : {source}")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    print(f"Copié vers {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
