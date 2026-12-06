"""Startpunkt: ``python -m robiemu [--host HOST] [--http-port PORT]``.

Mit ``--headless`` laufen nur Simulation und TCP-Server, ohne Weboberfläche
(M8, ``python -m robiemu --headless [--tcp-port 3000] [--scene datei.json]``).
I/O-Einstiegspunkt, durch Integrationstests abgedeckt.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Sequence

import uvicorn

from robiemu.app import create_app
from robiemu.config import parse_args
from robiemu.runtime import run_headless


def run(argv: Sequence[str] | None = None) -> None:
    """Startet RobiEmu und blockiert bis zum Beenden (Ctrl+C)."""
    settings = parse_args(sys.argv[1:] if argv is None else argv)
    if settings.headless:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        asyncio.run(run_headless(settings))
        return
    print(f"RobiEmu läuft auf {settings.url}  (Beenden mit Ctrl+C)", flush=True)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.http_port, log_level="info")


if __name__ == "__main__":
    run()
