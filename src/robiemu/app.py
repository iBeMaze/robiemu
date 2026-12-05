"""Composition Root: setzt Model, Controller und View zusammen.

In M0 besteht die Anwendung nur aus dem Web-Controller. Ab M10 werden hier
Simulation, Sim-Loop, Broadcast und TCP-Server im ``lifespan`` gestartet
(architecture.md §2.4). I/O-Einstiegspunkt, durch Integrationstests abgedeckt.
"""

from __future__ import annotations

from fastapi import FastAPI

from robiemu.config import Settings
from robiemu.controller.web.app import create_web_app


def create_app(settings: Settings) -> FastAPI:
    """Erzeugt die vollständige Anwendung für die gegebenen Einstellungen."""
    app = create_web_app()
    app.state.settings = settings
    return app
