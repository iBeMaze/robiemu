"""asyncio-TCP-Server für die Robi-Steuerprogramme (M8, ADR-03, ADR-16).

I/O-Einstiegspunkt ohne eigene Protokoll-, Befehls- oder Simulationslogik.
Die Logik liegt in ``protocol`` (Zeilen, Parsing, Antwortformat),
``session`` (Ein-Verbindungs-Regel, Antwort pro Zeile), ``commands`` und im
Model. Abgedeckt durch ``tests/integration/test_tcp_server.py``.

Lebenszyklus einer Sitzung (architecture.md §3.2.2):

1. Annehmen. :class:`SessionSlot` prüft und belegt ohne ``await`` (R2).
   Weitere Verbindungen werden sofort geschlossen und protokolliert, ohne die
   Simulation zu berühren (OQ-14).
2. Lesen mit Inaktivitäts-Timeout. Der Timer startet beim Verbindungsaufbau
   und wird **nur** bei jedem vollständigen, nicht-leeren Request
   zurückgesetzt (OQ-15). Leere Zeilen, unvollständige Fragmente und das
   Senden setzen ihn nicht zurück.
3. Zeilen in Reihenfolge beantworten. Nach spätestens ``yield_every``
   Requests werden die Antworten gesendet und mit ``asyncio.sleep(0)``
   abgegeben (R4). Jedes ``drain`` ist durch das Sende-Timeout begrenzt.
4. Bei ``LineTooLongError`` zuerst ``complete_lines`` beantworten, danach
   alles verwerfen und schliessen (COM-14).
5. Ende (EOF, Abbruch, Timeout, Sende-Timeout, Überlänge, Cancellation):
   Freigabe ohne ``await`` und, nur falls noch Besitzer, Motorstopp und
   Status ``idle``. Danach den Socket schliessen.
"""

from __future__ import annotations

import asyncio
import logging

from robiemu.controller.tcp.protocol import LineTooLongError, split_lines
from robiemu.controller.tcp.session import SessionSlot, answer_line
from robiemu.model.simulation import Simulation

log = logging.getLogger("robiemu.tcp")

READ_SIZE = 4096
CLOSE_TIMEOUT = 1.0   # s, Warten auf das Schliessen eines Sockets


class _SessionEnd(Exception):
    """Vom Server ausgelöstes Sitzungsende mit Grund für das Log.

    ``abort``: Socket sofort abbrechen (Client liest nicht). Sonst geordnet
    schliessen, damit bereits geschriebene Antworten noch ankommen.
    """

    def __init__(self, reason: str, *, abort: bool = False) -> None:
        """Speichert Grund und Art des Schliessens."""
        super().__init__(reason)
        self.abort = abort


class TcpServer:
    """TCP-Server mit höchstens einer Steuerverbindung gleichzeitig."""

    def __init__(
        self,
        simulation: Simulation,
        host: str,
        port: int,
        *,
        idle_timeout: float,
        send_timeout: float,
        max_line_bytes: int,
        yield_every: int,
    ) -> None:
        """Speichert die Einstellungen; :meth:`start` öffnet den Port."""
        self._simulation = simulation
        self._host = host
        self._requested_port = port
        self._idle_timeout = idle_timeout
        self._send_timeout = send_timeout
        self._max_line_bytes = max_line_bytes
        self._yield_every = yield_every
        self._slot = SessionSlot()
        self._handlers: set[asyncio.Task[None]] = set()
        self._server: asyncio.Server | None = None
        self._closing = False
        self._peer: str | None = None

    # ------------------------------------------------------------------ Lebenszyklus

    async def start(self) -> None:
        """Bindet den Port und nimmt Verbindungen an."""
        self._server = await asyncio.start_server(self._handle_connection, self._host, self._requested_port)
        log.info("TCP-Server läuft auf %s:%d", self._host, self.port)

    @property
    def port(self) -> int:
        """Tatsächlich gebundener Port (auch bei Port 0, OQ-08)."""
        if self._server is None or not self._server.sockets:
            raise RuntimeError("TCP-Server läuft nicht")
        return self._server.sockets[0].getsockname()[1]

    @property
    def connected(self) -> bool:
        """Ist gerade ein Steuerprogramm verbunden?"""
        return self._slot.busy

    @property
    def running(self) -> bool:
        """Nimmt der Server Verbindungen an (gestartet und nicht beim Herunterfahren)?"""
        return self._server is not None and not self._closing

    @property
    def peer(self) -> str | None:
        """Adresse ``host:port`` des verbundenen Steuerprogramms oder ``None`` (Metadaten für die View)."""
        return self._peer

    async def close(self) -> None:
        """Beendet den Server kontrolliert: nicht mehr annehmen, Sitzungen beenden, warten.

        Handler, die erst während des Schliessens starten (Verbindung im selben
        Moment angenommen), sehen ``_closing`` und schliessen sofort. Das Abbrechen
        wird wiederholt, bis kein Handler mehr läuft.
        """
        server = self._server
        if server is None or self._closing:
            return
        self._closing = True
        server.close()
        # Nur unfertige Handler: Fertige stehen bis zu ihrem done-Callback noch in
        # _handlers, und gather über fertige Tasks suspendiert nicht (Endlosschleife).
        while pending := [task for task in self._handlers if not task.done()]:
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
        await server.wait_closed()
        self._server = None
        log.info("TCP-Server beendet")

    # ------------------------------------------------------------------ Verbindung

    async def _handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Handler pro Verbindung: Sitzung belegen, bedienen, aufräumen."""
        task = asyncio.current_task()
        assert task is not None
        self._handlers.add(task)
        task.add_done_callback(self._handlers.discard)
        peer = writer.get_extra_info("peername")
        token = object()
        if self._closing:
            log.info("Verbindung von %s beim Herunterfahren geschlossen", peer)
            await self._close_writer(writer, abort=False)
            return
        if not self._slot.try_acquire(token):          # R2: Prüfen + Belegen ohne await
            log.warning("Zweite Verbindung von %s abgewiesen (bereits verbunden)", peer)
            await self._close_writer(writer, abort=False)
            return
        self._peer = _format_peer(peer)
        self._simulation.set_client_connected(True)
        log.info("Steuerprogramm verbunden: %s", peer)
        abort = False
        try:
            await self._serve(reader, writer)
            log.info("Verbindung von %s regulär beendet", peer)
        except _SessionEnd as end:
            abort = end.abort
            log.warning("Verbindung von %s geschlossen: %s", peer, end)
        except OSError as exc:                         # inkl. ConnectionResetError, BrokenPipeError
            abort = True
            log.warning("Verbindung von %s abgebrochen: %r", peer, exc)
        except asyncio.CancelledError:
            log.info("Verbindung von %s beim Herunterfahren beendet", peer)
            raise
        finally:
            if self._slot.release(token):              # ohne await: alte Sitzung berührt keine neue
                self._peer = None
                self._simulation.set_client_connected(False)   # Motorstopp + idle
            await self._close_writer(writer, abort=abort)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Lese-Antwort-Schleife bis EOF; Sitzungsende sonst über :class:`_SessionEnd`."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._idle_timeout
        rest = b""
        since_yield = 0
        while True:
            try:
                data = await asyncio.wait_for(reader.read(READ_SIZE), max(0.0, deadline - loop.time()))
            except TimeoutError:
                raise _SessionEnd(f"Inaktivitäts-Timeout ({self._idle_timeout:g} s)") from None
            if not data:
                return                                  # EOF; ein unvollständiger Rest wird verworfen
            try:
                lines, rest = split_lines(rest, data, self._max_line_bytes)
            except LineTooLongError as exc:
                await self._answer(exc.complete_lines, writer, since_yield)
                raise _SessionEnd(f"{exc}; Rest verworfen") from None
            if lines:
                deadline = loop.time() + self._idle_timeout   # Timer-Reset (OQ-15)
                since_yield = await self._answer(lines, writer, since_yield)

    async def _answer(self, lines: list[str], writer: asyncio.StreamWriter, since_yield: int) -> int:
        """Beantwortet die Zeilen in Reihenfolge; gibt nach ``yield_every`` Requests ab (R4).

        Rückgabe: Anzahl Requests seit der letzten Abgabe (über Datenblöcke hinweg).
        """
        responses: list[str] = []
        for line in lines:
            responses.append(answer_line(line, self._simulation))   # synchron, ohne await (R1)
            since_yield += 1
            if since_yield >= self._yield_every:
                await self._send(writer, responses)
                responses = []
                since_yield = 0
                await asyncio.sleep(0)
        if responses:
            await self._send(writer, responses)
        return since_yield

    async def _send(self, writer: asyncio.StreamWriter, responses: list[str]) -> None:
        """Sendet Antworten; ``drain`` ist durch das Sende-Timeout begrenzt."""
        writer.write("".join(responses).encode("utf-8"))
        try:
            await asyncio.wait_for(writer.drain(), self._send_timeout)
        except TimeoutError:
            raise _SessionEnd(f"Sende-Timeout ({self._send_timeout:g} s), Client liest nicht", abort=True) from None

    @staticmethod
    async def _close_writer(writer: asyncio.StreamWriter, *, abort: bool) -> None:
        """Schliesst den Socket: sofort (``abort``) oder geordnet, nach ``CLOSE_TIMEOUT`` doch sofort."""
        if abort:
            writer.transport.abort()
        else:
            writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), CLOSE_TIMEOUT)
        except TimeoutError:
            writer.transport.abort()
        except OSError:
            pass                                        # Gegenstelle bereits weg


def _format_peer(peer: object) -> str | None:
    """``(host, port, …)`` aus ``getpeername`` → ``"host:port"``.

    >>> _format_peer(("127.0.0.1", 50123)), _format_peer(("::1", 4, 0, 0)), _format_peer(None)
    ('127.0.0.1:50123', '[::1]:4', None)
    """
    if not isinstance(peer, tuple) or len(peer) < 2:
        return None
    host, port = peer[0], peer[1]
    return f"[{host}]:{port}" if ":" in str(host) else f"{host}:{port}"
