"""Einstellungen von RobiEmu und Auswertung der Kommandozeile."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 8000


@dataclass(frozen=True)
class Settings:
    """Laufzeiteinstellungen der Anwendung.

    >>> Settings()
    Settings(host='127.0.0.1', http_port=8000)
    >>> Settings(http_port=9000).url
    'http://127.0.0.1:9000/'
    """

    host: str = DEFAULT_HOST
    http_port: int = DEFAULT_HTTP_PORT

    @property
    def url(self) -> str:
        """Adresse der Weboberfläche.

        >>> Settings(host="localhost", http_port=8080).url
        'http://localhost:8080/'
        """
        return f"http://{self.host}:{self.http_port}/"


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


def parse_args(argv: Sequence[str]) -> Settings:
    """Erzeugt die Einstellungen aus Kommandozeilenargumenten.

    >>> parse_args([])
    Settings(host='127.0.0.1', http_port=8000)
    >>> parse_args(["--host", "0.0.0.0", "--http-port", "9000"])
    Settings(host='0.0.0.0', http_port=9000)
    """
    parser = argparse.ArgumentParser(prog="python -m robiemu", description="RobiEmu starten")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Adresse der Weboberfläche")
    parser.add_argument(
        "--http-port", type=port_number, default=DEFAULT_HTTP_PORT, help="Port der Weboberfläche"
    )
    args = parser.parse_args(list(argv))
    return Settings(host=args.host, http_port=args.http_port)
