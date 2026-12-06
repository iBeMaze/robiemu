"""Reine Sitzungslogik des TCP-Servers (M8): ohne Socket und ohne ``asyncio``.

* :class:`SessionSlot` setzt die Ein-Verbindungs-Regel um (COM-09, OQ-14).
  Prüfen und Belegen ist **ein** synchroner Aufruf (R2). Nur der aktuelle
  Besitzer kann freigeben. Der verspätete Cleanup einer alten Verbindung
  wirkt also nicht auf eine neue Verbindung.
* :func:`answer_line` beantwortet genau eine nicht-leere Request-Zeile mit
  genau einer Antwortzeile (COM-03, COM-08). Die Protokoll-, Befehls- und
  Simulationslogik liegt in ``protocol``, ``commands`` und im Model.
"""

from __future__ import annotations

import logging

from robiemu.controller.commands import execute
from robiemu.controller.tcp.protocol import ProtocolError, format_response, parse_request
from robiemu.model.simulation import Simulation

log = logging.getLogger("robiemu.tcp")


class SessionSlot:
    """Platz für höchstens eine TCP-Sitzung gleichzeitig.

    >>> slot, first, second = SessionSlot(), object(), object()
    >>> slot.try_acquire(first), slot.try_acquire(second), slot.busy
    (True, False, True)
    >>> slot.release(second), slot.busy          # Fremder gibt nicht frei
    (False, True)
    >>> slot.release(first), slot.busy
    (True, False)
    """

    def __init__(self) -> None:
        """Erzeugt einen freien Platz.

        >>> SessionSlot().busy
        False
        """
        self._owner: object | None = None

    @property
    def busy(self) -> bool:
        """Ist eine Sitzung aktiv?

        >>> slot = SessionSlot(); slot.try_acquire("a"); slot.busy
        True
        True
        """
        return self._owner is not None

    def try_acquire(self, owner: object) -> bool:
        """Belegt den Platz für ``owner``, falls er frei ist (Prüfen und Belegen ohne ``await``, R2).

        >>> slot = SessionSlot()
        >>> slot.try_acquire("a"), slot.try_acquire("a")
        (True, False)
        """
        if self._owner is not None:
            return False
        self._owner = owner
        return True

    def release(self, owner: object) -> bool:
        """Gibt den Platz frei, aber nur wenn ``owner`` ihn noch besitzt.

        Rückgabe ``True`` heisst: Diese Sitzung war die aktive, der Aufrufer
        muss den Verbindungsstatus zurücksetzen (Motorstopp, ``idle``).

        Verspäteter Cleanup einer alten Sitzung nach Belegung durch eine neue:

        >>> slot = SessionSlot(); old, new = object(), object()
        >>> slot.try_acquire(old), slot.release(old), slot.try_acquire(new)
        (True, True, True)
        >>> slot.release(old), slot.busy
        (False, True)
        """
        if self._owner is not owner:
            return False
        self._owner = None
        return True


def answer_line(line: str, simulation: Simulation) -> str:
    """Beantwortet eine nicht-leere Request-Zeile mit genau einer Antwortzeile.

    Unbekannte oder fehlerhafte Requests (``ProtocolError``) und vom Model
    abgelehnte Werte (``ValueError``) ergeben eine leere Zeile und einen
    Log-Eintrag. Der Zustand bleibt dabei unverändert (W-04, COM-08).

    >>> from robiemu.model.environment import example_scene
    >>> sim = Simulation(example_scene())
    >>> answer_line("drive 50", sim), sim.state.left_command
    ('\\r\\n', 50)
    >>> answer_line("getDistSensorValues", sim)
    '100 100 1000 1000 983 983 690 690 260 260\\r\\n'
    >>> before = sim.state
    >>> answer_line("fly 3", sim), answer_line("setPatternLED 9 0 True", sim), sim.state == before
    ('\\r\\n', '\\r\\n', True)

    Lehnt das Model einen geparsten Wert ab, gilt dasselbe (Absicherung, NFR-06):

    >>> class StrictSimulation(Simulation):
    ...     def drive(self, speed: float) -> None:
    ...         raise ValueError("abgelehnt")
    >>> answer_line("drive 5", StrictSimulation(example_scene()))
    '\\r\\n'
    """
    try:
        result = execute(parse_request(line), simulation)
    except (ProtocolError, ValueError) as exc:
        log.warning("Ungültiger Request %r: %s", line, exc)
        return format_response(None)
    response = format_response(result)
    if log.isEnabledFor(logging.DEBUG):
        log.debug("Request %r → Antwort %r", line, response)
    return response
