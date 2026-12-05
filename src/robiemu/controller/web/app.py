"""FastAPI-Anwendung des Web-Controllers (I/O-Schicht).

Liefert die statische View aus und stellt den WebSocket-Endpunkt ``/ws``
bereit. Die Nachrichtenlogik liegt rein in :mod:`robiemu.controller.web.messages`.
Dieses Modul ist ein I/O-Einstiegspunkt und durch Integrationstests abgedeckt
(Ausnahme der Doctest-Pflicht, siehe test_strategy.md §7).
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from robiemu import __version__
from robiemu.controller.web.messages import handle_client_message, hello_message

STATIC_DIR = Path(__file__).resolve().parents[2] / "view" / "static"


def create_web_app() -> FastAPI:
    """Erzeugt die FastAPI-App mit WebSocket-Endpunkt und statischer View."""
    app = FastAPI(title="RobiEmu", version=__version__)

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_json(hello_message(__version__))
        try:
            while True:
                raw = await websocket.receive_text()
                await websocket.send_json(handle_client_message(raw, time.time()))
        except WebSocketDisconnect:
            return

    # Zuletzt einhängen: "/" würde sonst auch "/ws" abfangen.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="view")
    return app
