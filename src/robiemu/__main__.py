"""Startpunkt: ``python -m robiemu [--host HOST] [--http-port PORT] [--tcp-port PORT] [--scene DATEI]``.

Ab M10 startet **ein** Befehl Weboberfläche, Echtzeit-Simulation und
TCP-Server in einem Prozess mit einer Event-Loop (ADR-02, ADR-17).

* uvicorn läuft ausdrücklich mit **einem** Worker (F-15). ``WEB_CONCURRENCY``
  und ähnliche Umgebungseinstellungen können keine weiteren Prozesse und damit
  keine zweite Simulation erzeugen.
* Die Startmeldung erscheint erst, wenn HTTP- und TCP-Port tatsächlich
  gebunden sind, und nennt die gebundenen Ports (auch bei Port 0).
* Exit-Code 0 nach Ctrl+C/SIGTERM, 1 wenn der Start scheitert (z. B. Port
  belegt) oder ein Hintergrund-Task ausfällt (F-32).

Mit ``--headless`` laufen nur Simulation und TCP-Server, ohne Weboberfläche
(M8). I/O-Einstiegspunkt, durch Integrationstests abgedeckt.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys
from collections.abc import Callable, Sequence

import uvicorn
from fastapi import FastAPI

from robiemu.app import create_app
from robiemu.config import Settings, parse_args
from robiemu.runtime import run_headless

STARTUP_POLL_S = 0.02


def uvicorn_config(app: object, settings: Settings) -> uvicorn.Config:
    """uvicorn-Konfiguration mit genau einem Worker (F-15)."""
    return uvicorn.Config(
        app, host=settings.host, port=settings.http_port, workers=1, reload=False, log_level="info",
    )


async def serve_web(settings: Settings, configure: Callable[[FastAPI], None] | None = None) -> int:
    """Webapp mit Runtime und Broadcast bis zum Beenden; liefert den Exit-Code.

    ``configure`` ergänzt die App vor dem Start (nur für Messungen, z. B.
    ``benchmarks/web_server.py``).
    """
    failures: list[BaseException] = []
    server: uvicorn.Server | None = None

    def on_fatal(error: BaseException) -> None:
        failures.append(error)
        if server is not None:
            server.should_exit = True                  # kontrolliert herunterfahren statt scheinbar weiterlaufen

    app = create_app(settings, on_fatal=on_fatal)
    if configure is not None:
        configure(app)
    server = uvicorn.Server(uvicorn_config(app, settings))
    serving = asyncio.create_task(_serve(server), name="uvicorn")
    while not server.started and not serving.done():
        await asyncio.sleep(STARTUP_POLL_S)
    if server.started:
        http_port = server.servers[0].sockets[0].getsockname()[1]
        print(
            f"RobiEmu läuft auf http://{settings.host}:{http_port}/ – TCP-Server "
            f"{settings.host}:{app.state.runtime.tcp.port}, Physik {settings.physics_hz:g} Hz, "
            f"Broadcast {settings.broadcast_hz:g} Hz  (Beenden mit Ctrl+C)",
            flush=True,
        )
    started = server.started and await serving
    if failures:
        print(f"RobiEmu wegen eines Fehlers beendet: {failures[0]!r}", file=sys.stderr, flush=True)
        return 1
    if not started:
        print("RobiEmu konnte nicht gestartet werden (siehe Log).", file=sys.stderr, flush=True)
        return 1
    return 0


async def _serve(server: uvicorn.Server) -> bool:
    """Lässt uvicorn laufen; ``False``, wenn der Start scheitert.

    uvicorn beendet einen gescheiterten Start (Lifespan-Fehler, Port belegt)
    mit ``SystemExit``. asyncio würde diesen aus dem Task direkt aus der
    Event-Loop werfen; hier wird er zum Rückgabewert.
    """
    try:
        await server.serve()
    except SystemExit:
        return False
    return True


def _ignore_signal(signum: int, frame: object) -> None:
    """Nach dem Herunterfahren wiederholt uvicorn das Signal; es soll dann nichts mehr auslösen."""


def run(argv: Sequence[str] | None = None) -> None:
    """Startet RobiEmu und blockiert bis zum Beenden (Ctrl+C)."""
    settings = parse_args(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if settings.headless:
        sys.exit(asyncio.run(run_headless(settings)))
    # uvicorn fängt SIGINT/SIGTERM selbst ab und löst sie nach dem Herunterfahren erneut aus;
    # diese Handler sorgen dafür, dass das kein KeyboardInterrupt bzw. Abbruch durch SIGTERM wird.
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, _ignore_signal)
    sys.exit(asyncio.run(serve_web(settings)))


if __name__ == "__main__":
    run()
