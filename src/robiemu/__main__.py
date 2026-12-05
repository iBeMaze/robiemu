"""Startpunkt: ``python -m robiemu [--host HOST] [--http-port PORT]``.

I/O-Einstiegspunkt, durch einen Integrationstest abgedeckt.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

import uvicorn

from robiemu.app import create_app
from robiemu.config import parse_args


def run(argv: Sequence[str] | None = None) -> None:
    """Startet den Webserver und blockiert bis zum Beenden (Ctrl+C)."""
    settings = parse_args(sys.argv[1:] if argv is None else argv)
    print(f"RobiEmu läuft auf {settings.url}  (Beenden mit Ctrl+C)", flush=True)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.http_port, log_level="info")


if __name__ == "__main__":
    run()
