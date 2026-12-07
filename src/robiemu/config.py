"""Einstellungen von RobiEmu und Auswertung der Kommandozeile.

Werte aus offenen Fragen sind hier Konfiguration, keine Konstanten im Code:
TCP-Port (OQ-08), Inaktivitäts-Timeout (OQ-15), Sende-Timeout, maximale
Zeilenlänge (OQ-28), Abgabe an andere Tasks (R4) und Physik-Takt (ADR-04).
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 8000
DEFAULT_TCP_PORT = 3000              # OQ-08 (Prompt 028), wie RobiSim3D
DEFAULT_TCP_IDLE_TIMEOUT = 60.0      # s, OQ-15 (Prompt 028)
DEFAULT_TCP_SEND_TIMEOUT = 1.0       # s, vorläufig (Prompt 028)
DEFAULT_TCP_MAX_LINE_BYTES = 1024    # OQ-28, ADR-16
DEFAULT_TCP_YIELD_EVERY = 4          # R4: Prompt 028 vorläufig 16, Prompt 029 auf 4 reduziert
DEFAULT_PHYSICS_HZ = 100.0           # ADR-04, dt = 10 ms
DEFAULT_BROADCAST_HZ = 30.0          # NFR-10: Sollfrequenz der Zustands-Updates an die Browser (M10)


@dataclass(frozen=True)
class Settings:
    """Laufzeiteinstellungen der Anwendung.

    ``host`` gilt für Weboberfläche und TCP-Server. ``tcp_port = 0`` lässt das
    Betriebssystem einen freien Port wählen (der gebundene Port ist danach am
    Server abfragbar).

    >>> s = Settings()
    >>> s.host, s.http_port, s.tcp_port, s.tcp_idle_timeout, s.tcp_send_timeout
    ('127.0.0.1', 8000, 3000, 60.0, 1.0)
    >>> s.tcp_max_line_bytes, s.tcp_yield_every, s.physics_dt, s.headless, s.scene_path
    (1024, 4, 0.01, False, None)
    >>> s.broadcast_hz, round(s.broadcast_period, 6)
    (30.0, 0.033333)
    >>> Settings(http_port=9000).url
    'http://127.0.0.1:9000/'
    """

    host: str = DEFAULT_HOST
    http_port: int = DEFAULT_HTTP_PORT
    tcp_port: int = DEFAULT_TCP_PORT
    tcp_idle_timeout: float = DEFAULT_TCP_IDLE_TIMEOUT
    tcp_send_timeout: float = DEFAULT_TCP_SEND_TIMEOUT
    tcp_max_line_bytes: int = DEFAULT_TCP_MAX_LINE_BYTES
    tcp_yield_every: int = DEFAULT_TCP_YIELD_EVERY
    physics_hz: float = DEFAULT_PHYSICS_HZ
    broadcast_hz: float = DEFAULT_BROADCAST_HZ
    headless: bool = False
    scene_path: str | None = None

    @property
    def url(self) -> str:
        """Adresse der Weboberfläche.

        >>> Settings(host="localhost", http_port=8080).url
        'http://localhost:8080/'
        """
        return f"http://{self.host}:{self.http_port}/"

    @property
    def physics_dt(self) -> float:
        """Fester Physik-Zeitschritt in s.

        >>> Settings(physics_hz=50.0).physics_dt
        0.02
        """
        return 1.0 / self.physics_hz

    @property
    def broadcast_period(self) -> float:
        """Abstand der periodischen Snapshots an die Browser in s.

        >>> Settings(broadcast_hz=10.0).broadcast_period
        0.1
        """
        return 1.0 / self.broadcast_hz


def port_number(text: str) -> int:
    """Wandelt Text in eine Portnummer 0–65535 um (0 = beliebiger freier Port).

    >>> port_number("8000")
    8000
    >>> port_number("0")
    0
    >>> port_number("70000")
    Traceback (most recent call last):
    ...
    argparse.ArgumentTypeError: Port muss zwischen 0 und 65535 liegen: 70000
    >>> port_number("abc")
    Traceback (most recent call last):
    ...
    argparse.ArgumentTypeError: keine Ganzzahl: 'abc'
    """
    try:
        port = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"keine Ganzzahl: {text!r}") from None
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"Port muss zwischen 0 und 65535 liegen: {port}")
    return port


def positive_seconds(text: str) -> float:
    """Wandelt Text in eine endliche, positive Dauer in Sekunden um.

    >>> positive_seconds("60"), positive_seconds("0.5")
    (60.0, 0.5)
    >>> for bad in ("0", "-1", "inf", "abc"):
    ...     try:
    ...         positive_seconds(bad)
    ...     except argparse.ArgumentTypeError as exc:
    ...         print(exc)
    Dauer muss endlich und > 0 sein: '0'
    Dauer muss endlich und > 0 sein: '-1'
    Dauer muss endlich und > 0 sein: 'inf'
    keine Zahl: 'abc'
    """
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"keine Zahl: {text!r}") from None
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"Dauer muss endlich und > 0 sein: {text!r}")
    return value


def parse_args(argv: Sequence[str]) -> Settings:
    """Erzeugt die Einstellungen aus Kommandozeilenargumenten.

    >>> parse_args([]) == Settings()
    True
    >>> s = parse_args(["--host", "0.0.0.0", "--http-port", "9000"])
    >>> s.host, s.http_port
    ('0.0.0.0', 9000)
    >>> s = parse_args(["--headless", "--tcp-port", "0", "--tcp-timeout", "5", "--scene", "a.json"])
    >>> s.headless, s.tcp_port, s.tcp_idle_timeout, s.scene_path
    (True, 0, 5.0, 'a.json')
    """
    parser = argparse.ArgumentParser(prog="python -m robiemu", description="RobiEmu starten")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Adresse von Weboberfläche und TCP-Server")
    parser.add_argument(
        "--http-port", type=port_number, default=DEFAULT_HTTP_PORT, help="Port der Weboberfläche"
    )
    parser.add_argument(
        "--tcp-port", type=port_number, default=DEFAULT_TCP_PORT,
        help="Port für die Steuerprogramme (0 = automatisch)",
    )
    parser.add_argument(
        "--tcp-timeout", type=positive_seconds, default=DEFAULT_TCP_IDLE_TIMEOUT,
        help="Inaktivitäts-Timeout der TCP-Verbindung in s",
    )
    parser.add_argument("--scene", default=None, help="Szene als JSON-Datei (Standard: Beispielszene)")
    parser.add_argument(
        "--headless", action="store_true",
        help="nur Simulation und TCP-Server, ohne Weboberfläche (M8)",
    )
    args = parser.parse_args(list(argv))
    return Settings(
        host=args.host,
        http_port=args.http_port,
        tcp_port=args.tcp_port,
        tcp_idle_timeout=args.tcp_timeout,
        headless=args.headless,
        scene_path=args.scene,
    )
