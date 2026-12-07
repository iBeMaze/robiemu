"""Zustellung von Nachrichten an alle Browser (ADR-07, M9; wiederverwendet vom Broadcast in M10).

Jeder Browser erhält einen eigenen :class:`Channel` mit eigenem Sender-Task:

* **Antworten** an genau diesen Browser (``pong``, ``error``) stehen in einer
  FIFO-Warteschlange und gehen nie verloren. Läuft sie über
  (``max_replies``), gilt der Browser als hängend und wird entfernt.
* **Snapshots** belegen genau einen Platz: Ein neuer ersetzt einen noch nicht
  gesendeten älteren („latest wins“). Ein langsamer Browser verpasst
  Zwischenstände, bremst aber niemanden.
* :meth:`ClientHub.publish` legt nur ab, ohne ``await`` (R3: über eine Kopie
  der Client-Menge). Den Snapshot erzeugt und kodiert der Aufrufer **einmal**.
* Jeder Sendevorgang ist durch ``send_timeout`` begrenzt. Ein Browser, der
  nicht liest oder einen Fehler auslöst, wird entfernt und geschlossen.
* Ein entfernter Browser löst nichts mehr aus (F-36): :meth:`ClientHub.receive`
  liefert für ihn ``None``, auch wenn sein Empfang noch wartet oder gleichzeitig
  eine Nachricht eintrifft. Damit enden Sender-, Empfangs- und Close-Task
  spätestens nach ``send_timeout``.
* Zähler (``snapshots_sent``, ``replies_sent``, ``snapshots_replaced``,
  ``dropped``) machen die Zustellung messbar (NFR-10).

Der Hub kennt weder FastAPI noch das Model: ``send``/``close`` sind beliebige
Coroutinen-Funktionen (testbar ohne Netzwerk). Die Nachrichten sind bereits
kodierter JSON-Text.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from typing import TypeVar

log = logging.getLogger("robiemu.web")

T = TypeVar("T")
Send = Callable[[str], Awaitable[None]]
Close = Callable[[], Awaitable[None]]

DEFAULT_SEND_TIMEOUT_S = 1.0
DEFAULT_MAX_REPLIES = 64


class Channel:
    """Verbindung zu einem Browser: Antwort-FIFO, Snapshot-Platz und Sender-Task.

    >>> async def demo():
    ...     sent = []
    ...     async def send(text): sent.append(text)
    ...     async def close(): pass
    ...     hub = ClientHub()
    ...     channel = hub.connect(send, close, name="a")
    ...     hub.offer(channel, "s1"); hub.offer(channel, "s2"); hub.reply(channel, "pong")
    ...     await asyncio.sleep(0.01)
    ...     await hub.close()
    ...     return sent, channel.name
    >>> asyncio.run(demo())                  # Antwort zuerst, s1 wurde durch s2 ersetzt
    (['pong', 's2'], 'a')
    """

    def __init__(self, send: Send, close: Close, name: str) -> None:
        """Legt die Warteschlangen an; den Sender-Task startet :meth:`ClientHub.connect`.

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     channel = Channel(nothing, nothing, "x")
        ...     return channel.name, len(channel.replies), channel.snapshot, channel.task
        >>> asyncio.run(demo())
        ('x', 0, None, None)
        """
        self.send = send
        self.close = close
        self.name = name
        self.replies: deque[str] = deque()
        self.snapshot: str | None = None
        self.wake = asyncio.Event()
        self.gone = asyncio.Event()          # gesetzt, sobald der Hub den Browser entfernt hat (F-36)
        self.task: asyncio.Task[None] | None = None
        self.snapshots_sent = 0

    def next_message(self) -> str | None:
        """Nächste zu sendende Nachricht: zuerst Antworten in Reihenfolge, dann der neueste Snapshot.

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     channel = Channel(nothing, nothing, "x")
        ...     channel.snapshot = "s"; channel.replies.extend(["r1", "r2"])
        ...     return [channel.next_message() for _ in range(4)]
        >>> asyncio.run(demo())
        ['r1', 'r2', 's', None]
        """
        if self.replies:
            return self.replies.popleft()
        text, self.snapshot = self.snapshot, None
        return text


class ClientHub:
    """Menge der verbundenen Browser mit nicht blockierender Zustellung.

    Ein Browser, dessen ``send`` hängt, wird nach ``send_timeout`` entfernt; die
    anderen erhalten ihre Nachrichten trotzdem sofort:

    >>> async def demo():
    ...     fast = []
    ...     async def send_fast(text): fast.append(text)
    ...     async def send_stuck(text): await asyncio.sleep(3600)
    ...     closed = []
    ...     async def close_stuck(): closed.append("stuck")
    ...     async def close_fast(): pass
    ...     hub = ClientHub(send_timeout=0.05)
    ...     hub.connect(send_stuck, close_stuck, "stuck"); hub.connect(send_fast, close_fast, "fast")
    ...     hub.publish("s1")
    ...     await asyncio.sleep(0.01)
    ...     after_publish = list(fast)
    ...     await asyncio.sleep(0.2)
    ...     result = after_publish, hub.clients, closed
    ...     await hub.close()
    ...     return result
    >>> asyncio.run(demo())
    (['s1'], 1, ['stuck'])
    """

    def __init__(self, send_timeout: float = DEFAULT_SEND_TIMEOUT_S, max_replies: int = DEFAULT_MAX_REPLIES) -> None:
        """``send_timeout`` in s pro Nachricht; ``max_replies`` = Grenze der Antwort-FIFO.

        >>> hub = ClientHub(send_timeout=0.5, max_replies=8); hub.send_timeout, hub.max_replies, hub.clients
        (0.5, 8, 0)
        """
        self.send_timeout = send_timeout
        self.max_replies = max_replies
        self._channels: set[Channel] = set()
        self._closing: set[asyncio.Task[None]] = set()     # Referenzen halten (sonst ggf. vom GC entfernt)
        self.snapshots_sent = 0          # Zähler über alle (auch getrennte) Browser
        self.replies_sent = 0
        self.snapshots_replaced = 0      # vor dem Senden durch einen neueren ersetzt (latest wins)
        self.dropped = 0                 # wegen Timeout, Überlauf oder Fehler entfernt

    @property
    def clients(self) -> int:
        """Anzahl verbundener Browser.

        >>> ClientHub().clients
        0
        """
        return len(self._channels)

    def connect(self, send: Send, close: Close, name: str = "") -> Channel:
        """Registriert einen Browser und startet seinen Sender-Task (nur in laufender Loop).

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     hub = ClientHub(); hub.connect(nothing, nothing)
        ...     count = hub.clients; await hub.close(); return count, hub.clients
        >>> asyncio.run(demo())
        (1, 0)
        """
        channel = Channel(send, close, name)
        channel.task = asyncio.create_task(self._sender(channel), name=f"ws-sender {name}")
        self._channels.add(channel)
        return channel

    def is_connected(self, channel: Channel) -> bool:
        """Gehört der Browser noch zum Hub? Nach dem Entfernen ist das endgültig ``False``.

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     hub = ClientHub(); channel = hub.connect(nothing, nothing)
        ...     before = hub.is_connected(channel); hub.disconnect(channel)
        ...     return before, hub.is_connected(channel), channel.gone.is_set()
        >>> asyncio.run(demo())
        (True, False, True)
        """
        return channel in self._channels

    async def receive(self, channel: Channel, receive: Callable[[], Awaitable[T]]) -> T | None:
        """Wartet auf die nächste Nachricht des Browsers, solange er zum Hub gehört (F-36).

        Liefert ``None``, sobald der Browser entfernt wurde, auch während
        ``receive`` noch wartet (der wartende Empfang wird dann abgebrochen) oder
        wenn Nachricht und Entfernen gleichzeitig eintreten. Fehler von
        ``receive`` (z. B. Verbindungsabbruch) werden weitergereicht.

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     async def forever(): await asyncio.sleep(3600)
        ...     async def message(): return "aktion"
        ...     hub = ClientHub(); channel = hub.connect(nothing, nothing)
        ...     first = await hub.receive(channel, message)
        ...     waiting = asyncio.create_task(hub.receive(channel, forever))
        ...     await asyncio.sleep(0.01); hub._drop(channel)
        ...     second = await asyncio.wait_for(waiting, 1)
        ...     third = await hub.receive(channel, message)          # entfernt: nichts mehr annehmen
        ...     await hub.close()
        ...     return first, second, third
        >>> asyncio.run(demo())
        ('aktion', None, None)
        """
        if channel not in self._channels:
            return None
        receiving = asyncio.ensure_future(receive())
        gone = asyncio.ensure_future(channel.gone.wait())
        try:
            await asyncio.wait((receiving, gone), return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (receiving, gone):
                task.cancel()
            await asyncio.wait((receiving, gone))          # beide Hilfs-Tasks sind danach sicher beendet
        if channel not in self._channels or receiving.cancelled():
            return None
        return receiving.result()

    def disconnect(self, channel: Channel) -> None:
        """Entfernt einen Browser und beendet seinen Sender-Task (idempotent, ohne ``await``).

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     hub = ClientHub(); channel = hub.connect(nothing, nothing)
        ...     hub.disconnect(channel); hub.disconnect(channel)
        ...     await asyncio.sleep(0)
        ...     return hub.clients, channel.task.cancelled()
        >>> asyncio.run(demo())
        (0, True)
        """
        self._channels.discard(channel)
        channel.gone.set()
        if channel.task is not None and channel.task is not asyncio.current_task():
            channel.task.cancel()

    def reply(self, channel: Channel, text: str) -> None:
        """Antwort nur an diesen Browser (FIFO); Überlauf → Browser hängt und wird entfernt.

        >>> async def demo():
        ...     async def stuck(text): await asyncio.sleep(3600)
        ...     async def nothing(): pass
        ...     hub = ClientHub(max_replies=2); channel = hub.connect(stuck, nothing)
        ...     for i in range(4):
        ...         hub.reply(channel, f"r{i}")
        ...     await asyncio.sleep(0)
        ...     return hub.clients
        >>> asyncio.run(demo())
        0
        """
        if channel not in self._channels:
            return
        if len(channel.replies) >= self.max_replies:
            log.warning("Browser %s liest nicht (Antwort-Warteschlange voll), Verbindung wird getrennt", channel.name)
            self._drop(channel)
            return
        channel.replies.append(text)
        channel.wake.set()

    def offer(self, channel: Channel, text: str) -> None:
        """Snapshot an diesen Browser; ersetzt einen noch nicht gesendeten (latest wins).

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     hub = ClientHub(); channel = hub.connect(nothing, nothing)
        ...     hub.offer(channel, "alt"); hub.offer(channel, "neu")
        ...     pending = channel.snapshot; await hub.close(); return pending
        >>> asyncio.run(demo())
        'neu'
        """
        if channel not in self._channels:
            return
        if channel.snapshot is not None:
            self.snapshots_replaced += 1
        channel.snapshot = text
        channel.wake.set()

    def publish(self, text: str) -> None:
        """Snapshot an alle Browser (ohne ``await``, über eine Kopie der Menge, R3).

        >>> async def demo():
        ...     got = {"a": [], "b": []}
        ...     async def nothing(): pass
        ...     hub = ClientHub()
        ...     for name in got:
        ...         hub.connect(lambda text, name=name: _append(got[name], text), nothing, name)
        ...     hub.publish("s"); await asyncio.sleep(0.01); await hub.close()
        ...     return got
        >>> async def _append(target, text): target.append(text)
        >>> asyncio.run(demo())
        {'a': ['s'], 'b': ['s']}
        """
        for channel in tuple(self._channels):
            self.offer(channel, text)

    async def close(self) -> None:
        """Beendet alle Sender-Tasks und wartet auf laufende Schliessvorgänge (Herunterfahren der App).

        >>> asyncio.run(ClientHub().close())
        """
        channels = tuple(self._channels)
        for channel in channels:
            self.disconnect(channel)
        for channel in channels:
            if channel.task is not None:
                with contextlib.suppress(asyncio.CancelledError):
                    await channel.task
        if self._closing:
            await asyncio.gather(*self._closing, return_exceptions=True)

    def _drop(self, channel: Channel) -> None:
        """Entfernt einen hängenden oder fehlerhaften Browser und schliesst ihn im Hintergrund.

        >>> async def demo():
        ...     closed = []
        ...     async def nothing(*_): pass
        ...     async def close(): closed.append(True)
        ...     hub = ClientHub(); channel = hub.connect(nothing, close)
        ...     hub._drop(channel); await asyncio.sleep(0.01)
        ...     return hub.clients, closed
        >>> asyncio.run(demo())
        (0, [True])
        """
        if channel in self._channels:
            self.dropped += 1
        self.disconnect(channel)
        task = asyncio.create_task(self._close_quietly(channel), name=f"ws-close {channel.name}")
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def _close_quietly(self, channel: Channel) -> None:
        """Schliesst die Verbindung, begrenzt durch ``send_timeout``; Fehler werden nur protokolliert.

        >>> async def demo():
        ...     async def nothing(*_): pass
        ...     async def broken(): raise OSError("weg")
        ...     await ClientHub()._close_quietly(Channel(nothing, broken, "x")); return "ok"
        >>> asyncio.run(demo())
        'ok'
        """
        try:
            await asyncio.wait_for(channel.close(), self.send_timeout)
        except (TimeoutError, Exception) as exc:   # Verbindung ist ohnehin unbrauchbar
            log.debug("Schliessen von %s fehlgeschlagen: %r", channel.name, exc)

    async def _sender(self, channel: Channel) -> None:
        """Sendet die Nachrichten eines Browsers nacheinander; Timeout oder Fehler → entfernen.

        >>> async def demo():
        ...     async def broken(text): raise ConnectionError("weg")
        ...     async def nothing(): pass
        ...     hub = ClientHub(); channel = hub.connect(broken, nothing)
        ...     hub.offer(channel, "s"); await asyncio.sleep(0.01)
        ...     return hub.clients
        >>> asyncio.run(demo())
        0
        """
        try:
            while True:
                await channel.wake.wait()
                channel.wake.clear()
                while True:
                    is_reply = bool(channel.replies)
                    if (text := channel.next_message()) is None:
                        break
                    await asyncio.wait_for(channel.send(text), self.send_timeout)
                    if is_reply:
                        self.replies_sent += 1
                    else:
                        self.snapshots_sent += 1
                        channel.snapshots_sent += 1
        except TimeoutError:
            log.warning("Browser %s liest nicht (Sende-Timeout %g s), Verbindung wird getrennt",
                        channel.name, self.send_timeout)
            self._drop(channel)
        except asyncio.CancelledError:
            raise
        except Exception as exc:                     # Verbindung abgebrochen o. ä.
            log.info("Browser %s nicht erreichbar (%r), wird entfernt", channel.name, exc)
            self._drop(channel)
