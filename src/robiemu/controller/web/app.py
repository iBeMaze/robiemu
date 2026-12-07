"""FastAPI-Anwendung des Web-Controllers (I/O-Schicht, M9).

Liefert die statische View aus und stellt den WebSocket-Endpunkt ``/ws``
bereit. Die Nachrichtenlogik liegt rein in :mod:`.messages` und
:mod:`.actions`, die Zustellung an die Browser in :mod:`.hub` (ADR-07).

Ablauf pro Browser:

1. ``hello`` (direkt), dann ein vollständiger ``snapshot``.
2. Jede Textnachricht wird synchron verarbeitet (R1). ``pong``/``error`` gehen
   nur an den Absender. Nach einer erfolgreichen Aktion erhalten **alle**
   Browser einen neuen Snapshot (einmal erzeugt und kodiert, R3).
3. Beim Trennen wird der Browser aus dem Hub entfernt.

Es gibt **eine** Simulation für alle Browser; sie kommt aus der Composition
Root (``robiemu.app``) und wird in M10 auch von Runtime und TCP-Server benutzt.
Der periodische Broadcast folgt in M10 und verwendet denselben Hub
(``app.state.hub.publish``).

I/O-Einstiegspunkt, durch Integrationstests abgedeckt (Ausnahme der
Doctest-Pflicht, siehe test_strategy.md §7).
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from robiemu import __version__
from robiemu.controller.web.actions import handle_client_message
from robiemu.controller.web.hub import DEFAULT_SEND_TIMEOUT_S, ClientHub
from robiemu.controller.web.messages import TcpStatus, encode, error_message, hello_message, snapshot_message
from robiemu.model.environment import Scene
from robiemu.model.simulation import Simulation

STATIC_DIR = Path(__file__).resolve().parents[2] / "view" / "static"


def create_web_app(
    simulation: Simulation,
    scenes: Mapping[str, Scene],
    tcp_status: Callable[[], TcpStatus | None] = lambda: None,
    send_timeout: float = DEFAULT_SEND_TIMEOUT_S,
) -> FastAPI:
    """Erzeugt die FastAPI-App mit WebSocket-Endpunkt und statischer View.

    ``tcp_status`` liefert die Metadaten des TCP-Servers für den Snapshot
    (M9: immer ``None``, der Server läuft noch nicht im Webserver).
    """
    hub = ClientHub(send_timeout=send_timeout)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await hub.close()

    app = FastAPI(title="RobiEmu", version=__version__, lifespan=lifespan)
    app.state.hub = hub

    def current_snapshot() -> str:
        return encode(snapshot_message(simulation.snapshot(), tcp_status()))

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text(encode(hello_message(__version__)))
        peer = f"{websocket.client.host}:{websocket.client.port}" if websocket.client else "?"
        channel = hub.connect(websocket.send_text, websocket.close, name=peer)
        hub.offer(channel, current_snapshot())
        try:
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    return
                text = message.get("text")
                if text is None:
                    hub.reply(channel, encode(error_message("ungültige Nachricht: Textnachricht (JSON) erwartet")))
                    continue
                # Verarbeiten und Snapshot erzeugen ohne await dazwischen (R1, R3).
                outcome = handle_client_message(text, simulation, scenes, time.time())
                if outcome.reply is not None:
                    hub.reply(channel, encode(outcome.reply))
                if outcome.changed:
                    hub.publish(current_snapshot())
        except (WebSocketDisconnect, RuntimeError):
            return                                    # Abbruch bzw. vom Hub geschlossen
        finally:
            hub.disconnect(channel)

    # Zuletzt einhängen: "/" würde sonst auch "/ws" abfangen.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="view")
    return app
