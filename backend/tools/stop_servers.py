"""Arrête les processus qui occupent les ports 8000 et 5173.

Sur Windows, deux processus peuvent écouter le même port ; le plus ancien
garde alors la place et reçoit les requêtes, avec une configuration
différente. Ce script libère les ports proprement.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys

PORTS = ["8000", "5173"]


def pids_on_port(port: str) -> list[int]:
    result = subprocess.run(
        ["netstat", "-ano"], capture_output=True, text=True, timeout=60, errors="replace"
    )
    pids = set()
    for line in (result.stdout or "").splitlines():
        if f":{port}" in line and "LISTENING" in line:
            parts = line.split()
            if parts:
                try:
                    pids.add(int(parts[-1]))
                except ValueError:
                    continue
    return sorted(pids)


def main() -> int:
    killed = []
    for port in PORTS:
        for pid in pids_on_port(port):
            if pid == os.getpid():
                continue
            try:
                os.kill(pid, signal.SIGTERM)
                killed.append((port, pid))
                print(f"Arrêté : PID {pid} sur le port {port}")
            except (ProcessLookupError, PermissionError) as exc:
                print(f"Impossible d'arrêter le PID {pid} ({port}) : {exc}")
    if not killed:
        print("Aucun processus à arrêter.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
