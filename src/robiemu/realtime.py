"""Fester Zeitschritt gegen die Wanduhr (ADR-04, ENV-08): reine Logik ohne Uhr.

Die Sim-Loop (``runtime``) misst die vergangene Wanduhrzeit und fragt den
:class:`FixedStepAccumulator`, wie viele Schritte mit festem ``dt`` fällig
sind. Liegt die Loop zu weit zurück (z. B. nach einer langen Blockade), werden
höchstens ``max_steps`` Schritte nachgeholt. Nur die überschüssigen
**vollständigen** Schritte werden verworfen und als ``dropped`` gezählt; der
Bruchteil eines Schritts bleibt in ``pending`` (F-33). Es gilt die Zeitbilanz
``Summe elapsed = ausgeführte Schritte · dt + dropped + pending``.

:class:`BroadcastSchedule` plant feste Sendezeitpunkte (M10, 30 Hz) nach einer
monotonen Uhr: keine Drift, verpasste Takte werden übersprungen statt in einer
Serie nachgeholt.
"""

from __future__ import annotations

import math

_EPS = 1e-9   # Schutz vor Rundungsfehlern bei elapsed / dt (z. B. 0.03 / 0.01)


class FixedStepAccumulator:
    """Zählt fällige Schritte mit festem ``dt``.

    >>> acc = FixedStepAccumulator(0.01)
    >>> acc.advance(0.025), acc.advance(0.005), acc.advance(0.0)
    (2, 1, 0)
    >>> acc = FixedStepAccumulator(0.01, max_steps=5)
    >>> acc.advance(1.0), round(acc.dropped, 6)       # 95 Schritte verworfen
    (5, 0.95)

    F-33: Nur vollständige Schritte werden verworfen, der Bruchteil bleibt:

    >>> acc = FixedStepAccumulator(0.01, max_steps=5)
    >>> acc.advance(0.105), round(acc.dropped, 9), round(acc.pending, 9)
    (5, 0.05, 0.005)
    """

    def __init__(self, dt: float, max_steps: int = 10) -> None:
        """Legt Zeitschritt und maximale Anzahl nachgeholter Schritte pro Aufruf fest.

        >>> FixedStepAccumulator(0.01).dt
        0.01
        >>> FixedStepAccumulator(0.0)
        Traceback (most recent call last):
        ...
        ValueError: dt muss endlich und > 0 sein: 0.0
        >>> FixedStepAccumulator(0.01, max_steps=0)
        Traceback (most recent call last):
        ...
        ValueError: max_steps muss >= 1 sein: 0
        """
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt muss endlich und > 0 sein: {dt!r}")
        if max_steps < 1:
            raise ValueError(f"max_steps muss >= 1 sein: {max_steps!r}")
        self.dt = dt
        self.max_steps = max_steps
        self.pending = 0.0
        self.dropped = 0.0

    def advance(self, elapsed: float) -> int:
        """Addiert vergangene Wanduhrzeit und liefert die Anzahl fälliger Schritte.

        >>> acc = FixedStepAccumulator(0.01)
        >>> acc.advance(0.03), acc.pending                # 0.03 / 0.01 ergibt 3, nicht 2
        (3, 0.0)
        >>> acc.advance(-0.1)
        Traceback (most recent call last):
        ...
        ValueError: elapsed muss endlich und >= 0 sein: -0.1
        """
        if not (math.isfinite(elapsed) and elapsed >= 0):
            raise ValueError(f"elapsed muss endlich und >= 0 sein: {elapsed!r}")
        self.pending += elapsed
        steps = math.floor(self.pending / self.dt + _EPS)
        self.pending = max(0.0, self.pending - steps * self.dt)
        if steps > self.max_steps:
            self.dropped += (steps - self.max_steps) * self.dt      # nur vollständige Schritte (F-33)
            steps = self.max_steps
        return steps

    def time_to_next_step(self) -> float:
        """Wanduhrzeit bis zum nächsten fälligen Schritt (für das Warten der Loop).

        >>> acc = FixedStepAccumulator(0.01); acc.advance(0.004)
        0
        >>> round(acc.time_to_next_step(), 6)
        0.006
        """
        return max(0.0, self.dt - self.pending)


class BroadcastSchedule:
    """Feste Sendezeitpunkte ``start + k · period`` nach einer monotonen Uhr (M10, NFR-10).

    :meth:`delay` sagt, wie lange bis zum nächsten Takt zu warten ist. Liegt die
    Loop zurück, werden verpasste Takte **übersprungen** (keine Nachholserie) und
    gezählt; der Takt bleibt trotzdem auf dem ursprünglichen Raster (keine Drift).

    >>> s = BroadcastSchedule(0.1, start=0.0)
    >>> s.delay(0.0), s.delay(0.03)                   # Takt 1 bei 0.1
    (0.1, 0.07)
    >>> s.tick(0.1); round(s.delay(0.1), 9)          # Takt 2 bei 0.2
    0.1
    >>> s.tick(0.45); round(s.delay(0.45), 9), s.skipped   # 0.2 und 0.3/0.4 verspätet → weiter bei 0.5
    (0.05, 2)
    """

    def __init__(self, period: float, start: float) -> None:
        """Takt ``period`` in s; der erste Sendezeitpunkt liegt bei ``start + period``.

        >>> BroadcastSchedule(1 / 30, 5.0).next_at == 5.0 + 1 / 30
        True
        >>> BroadcastSchedule(0.0, 0.0)
        Traceback (most recent call last):
        ...
        ValueError: period muss endlich und > 0 sein: 0.0
        """
        if not (math.isfinite(period) and period > 0):
            raise ValueError(f"period muss endlich und > 0 sein: {period!r}")
        self.period = period
        self.next_at = start + period
        self.skipped = 0

    def delay(self, now: float) -> float:
        """Wartezeit bis zum nächsten Sendezeitpunkt (nie negativ).

        >>> BroadcastSchedule(0.1, 0.0).delay(0.5)
        0.0
        """
        return max(0.0, self.next_at - now)

    def tick(self, now: float) -> None:
        """Ein Takt wurde zum Zeitpunkt ``now`` ausgeführt: nächsten Zeitpunkt auf dem Raster wählen.

        Der nächste Zeitpunkt liegt immer **nach** ``now``; dazwischen liegende
        Rasterpunkte gelten als übersprungen.

        >>> s = BroadcastSchedule(0.1, 0.0); s.tick(0.1000001); round(s.next_at, 9), s.skipped
        (0.2, 0)
        >>> s.tick(1.0); round(s.next_at, 9), s.skipped          # 0.2 ausgeführt (verspätet), 0.3…1.0 übersprungen
        (1.1, 8)
        >>> s.tick(1.0999); round(s.next_at, 9), s.skipped       # minimal zu früh aufgewacht → normaler Takt
        (1.2, 8)
        """
        now = max(now, self.next_at)          # zu frühes Aufwachen gilt als pünktlich (kein Doppeltakt)
        missed = math.floor((now - self.next_at) / self.period + _EPS)
        self.skipped += missed
        self.next_at += (missed + 1) * self.period
