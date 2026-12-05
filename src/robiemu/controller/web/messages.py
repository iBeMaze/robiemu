"""WebSocket-Nachrichten zwischen Browser und Server (reine Logik, ohne I/O).

M0 umfasst nur einen Verbindungstest (``hello`` und ``ping``/``pong``). Ab M9
kommen Snapshots und Aktionen hinzu (architecture.md §3.3).
"""

from __future__ import annotations

import json
from typing import Any

Message = dict[str, Any]


def hello_message(version: str) -> Message:
    """Begrüssung, die der Server direkt nach dem Verbindungsaufbau sendet.

    >>> hello_message("0.1.0")
    {'type': 'hello', 'app': 'RobiEmu', 'version': '0.1.0'}
    """
    return {"type": "hello", "app": "RobiEmu", "version": version}


def error_message(text: str) -> Message:
    """Fehlermeldung an den Browser; die Verbindung bleibt bestehen.

    >>> error_message("unbekannter Typ")
    {'type': 'error', 'message': 'unbekannter Typ'}
    """
    return {"type": "error", "message": text}


def _decode(raw: str) -> Message | None:
    """Dekodiert JSON; liefert ``None``, falls es kein JSON-Objekt ist.

    >>> _decode('{"type": "ping"}')
    {'type': 'ping'}
    >>> _decode("[1, 2]") is None
    True
    >>> _decode("kein json") is None
    True
    """
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def handle_client_message(raw: str, server_time: float) -> Message:
    """Beantwortet eine Nachricht des Browsers.

    ``ping`` wird mit ``pong`` beantwortet; die ``id`` wird unverändert
    zurückgegeben, damit der Browser die Umlaufzeit messen kann.

    >>> handle_client_message('{"type": "ping", "id": 7}', 12.5)
    {'type': 'pong', 'id': 7, 'server_time': 12.5}
    >>> handle_client_message('{"type": "drive"}', 0.0)
    {'type': 'error', 'message': "unbekannter Nachrichtentyp: 'drive'"}
    >>> handle_client_message("kaputt", 0.0)
    {'type': 'error', 'message': 'ungültige Nachricht: JSON-Objekt erwartet'}
    """
    message = _decode(raw)
    if message is None:
        return error_message("ungültige Nachricht: JSON-Objekt erwartet")
    if message.get("type") == "ping":
        return {"type": "pong", "id": message.get("id"), "server_time": server_time}
    return error_message(f"unbekannter Nachrichtentyp: {message.get('type')!r}")
