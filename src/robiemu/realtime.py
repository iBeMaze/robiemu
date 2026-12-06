"""Fester Zeitschritt gegen die Wanduhr (ADR-04, ENV-08): reine Logik ohne Uhr.

Die Sim-Loop (``runtime``) misst die vergangene Wanduhrzeit und fragt den
:class:`FixedStepAccumulator`, wie viele Schritte mit festem ``dt`` fällig
sind. Liegt die Loop zu weit zurück (z. B. nach einer langen Blockade), werden
höchstens ``max_steps`` Schritte nachgeholt. Der Rest wird verworfen und als
``dropped`` gezählt. Er ist damit für die Messung von NFR-03 sichtbar.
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
        if steps > self.max_steps:
            self.dropped += (steps - self.max_steps) * self.dt
            steps = self.max_steps
            self.pending = 0.0
        else:
            self.pending = max(0.0, self.pending - steps * self.dt)
        return steps

    def time_to_next_step(self) -> float:
        """Wanduhrzeit bis zum nächsten fälligen Schritt (für das Warten der Loop).

        >>> acc = FixedStepAccumulator(0.01); acc.advance(0.004)
        0
        >>> round(acc.time_to_next_step(), 6)
        0.006
        """
        return max(0.0, self.dt - self.pending)
