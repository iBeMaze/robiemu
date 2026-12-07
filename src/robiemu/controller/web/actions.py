"""Ausführung der Browser-Aktionen auf der gemeinsamen Simulation (reine Logik, M9).

Jede Aktion läuft **synchron** in einem Aufruf: Statusprüfung (z. B. die
OQ-25-Sperre) und Ausführung liegen ohne ``await`` dazwischen (R1).
Motor- und LED-Befehle gehen über :func:`robiemu.controller.commands.execute`
(gleiche Befehlsschicht wie TCP, ADR-06).

Ungültige Aktionen enden mit :class:`ActionError`. Das Model übernimmt
Änderungen erst nach erfolgreicher Prüfung, deshalb bleibt der Zustand bei
einem Fehler vollständig unverändert.

**OQ-25 (entschieden in Prompt 031, ergänzt in Prompt 037):** Solange ein
TCP-Client verbunden ist, hat das Steuerprogramm die Hoheit über Motoren und
Pattern-LEDs. Gesperrt sind dann die manuellen Befehle ``drive``, ``turn``,
``setLeftDriveSpeed``, ``setRightDriveSpeed`` und ``setPatternLED``. ``stop``
ist immer erlaubt und setzt nur die aktuellen Motorbefehle zurück, ohne
spätere TCP-Befehle zu sperren. Szenenbearbeitung, Positionieren des Robi,
Pause, Reset und Szenenwechsel bleiben möglich; die Sensorwerte stehen ohnehin
in jedem Snapshot.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from robiemu.controller.commands import (
    Drive,
    SetLeftDriveSpeed,
    SetPatternLED,
    SetRightDriveSpeed,
    Turn,
    execute,
)
from robiemu.controller.web.messages import (
    COMMANDS,
    Action,
    CommandAction,
    LoadScene,
    Message,
    MessageError,
    MoveObject,
    Ping,
    RemoveObject,
    Reset,
    RotateObject,
    SetPaused,
    error_message,
    parse_client_message,
    pong_message,
)
from robiemu.model.environment import Scene, example_scene
from robiemu.model.simulation import Simulation

TCP_OWNED_COMMANDS = (Drive, Turn, SetLeftDriveSpeed, SetRightDriveSpeed, SetPatternLED)
"""Manuelle Befehle, die bei verbundenem TCP-Client gesperrt sind (OQ-25): Motoren und Pattern-LEDs.
``Stop`` gehört bewusst nicht dazu."""

EXAMPLE_SCENE_NAME = "beispiel"


class ActionError(ValueError):
    """Aktion abgelehnt; der Zustand ist unverändert.

    >>> str(ActionError("unbekannte Szene: 'x'"))
    "unbekannte Szene: 'x'"
    """


def scene_catalog(start: Scene) -> dict[str, Scene]:
    """Sichere Szenenauswahl für ``load_scene``: nur bekannte Namen, keine Dateipfade (M9).

    Enthalten sind die Beispielszene und die Startszene (z. B. aus ``--scene``)
    unter ihrem Namen. Heisst die Startszene ebenfalls ``beispiel``, gilt sie.
    Die vollständige Szenenauswahl folgt in M12.

    >>> sorted(scene_catalog(example_scene()))
    ['beispiel']
    >>> from dataclasses import replace
    >>> sorted(scene_catalog(replace(example_scene(), name="wand")))
    ['beispiel', 'wand']
    """
    return {EXAMPLE_SCENE_NAME: example_scene(), start.name: start}


def apply_action(simulation: Simulation, action: Action, scenes: Mapping[str, Scene]) -> None:
    """Führt eine Aktion aus; Ablehnung → :class:`ActionError` ohne Zustandsänderung.

    >>> from robiemu.controller.commands import Stop
    >>> sim = Simulation(example_scene()); scenes = scene_catalog(sim.initial_scene)
    >>> apply_action(sim, CommandAction(Drive(50)), scenes); sim.state.left_command
    50
    >>> apply_action(sim, MoveObject("robot", 0.5, 0.25), scenes); sim.state.pose.x
    0.5

    OQ-25: Bei verbundenem TCP-Client sind Fahr- und LED-Befehle gesperrt, ``stop`` nicht.

    >>> sim.set_client_connected(True); sim.drive(30)            # Steuerprogramm fährt
    >>> try:
    ...     apply_action(sim, CommandAction(Turn(80)), scenes)
    ... except ActionError as exc:
    ...     print(exc)
    turn ist gesperrt, solange ein Steuerprogramm verbunden ist (OQ-25)
    >>> sim.state.left_command, sim.state.right_command
    (30, 30)
    >>> try:
    ...     apply_action(sim, CommandAction(SetPatternLED(0, 0, True)), scenes)
    ... except ActionError as exc:
    ...     print(exc)
    setPatternLED ist gesperrt, solange ein Steuerprogramm verbunden ist (OQ-25)
    >>> sim.state.pattern_leds[0][0]
    False
    >>> apply_action(sim, CommandAction(Stop()), scenes); sim.state.left_command
    0
    >>> sim.drive(40); sim.state.left_command                    # spätere TCP-Befehle wirken weiter
    40

    Fehler aus dem Model (Wert, ID) werden zu ``ActionError``:

    >>> for action in (MoveObject("robot", True, 0.5), RemoveObject("gibt-es-nicht"), LoadScene("/etc/passwd")):
    ...     try:
    ...         apply_action(sim, action, scenes)
    ...     except ActionError as exc:
    ...         print(exc)
    x muss eine Zahl sein, erhalten bool: True
    unbekannte Objekt-ID: 'gibt-es-nicht'
    unbekannte Szene: '/etc/passwd' (verfügbar: ['beispiel'])
    """
    try:
        _apply(simulation, action, scenes)
    except (ValueError, KeyError) as exc:
        if isinstance(exc, ActionError):
            raise
        text = exc.args[0] if exc.args else repr(exc)
        raise ActionError(str(text)) from None


def _apply(simulation: Simulation, action: Action, scenes: Mapping[str, Scene]) -> None:
    """Verteilt die Aktion auf die Fassade bzw. die Befehlsschicht (ohne ``await``, R1).

    >>> sim = Simulation(example_scene())
    >>> _apply(sim, SetPaused(True), {}); sim.paused
    True
    """
    match action:
        case CommandAction(command=command):
            if isinstance(command, TCP_OWNED_COMMANDS) and simulation.client_connected:
                name = _command_name(command)
                raise ActionError(f"{name} ist gesperrt, solange ein Steuerprogramm verbunden ist (OQ-25)")
            execute(command, simulation)
        case MoveObject(object_id=object_id, x=x, y=y):
            simulation.move_object(object_id, x, y)
        case RotateObject(object_id=object_id, angle=angle):
            simulation.rotate_object(object_id, angle)
        case RemoveObject(object_id=object_id):
            simulation.remove_object(object_id)
        case SetPaused(paused=paused):
            simulation.set_paused(paused)
        case Reset():
            simulation.reset()
        case LoadScene(name=name):
            if name not in scenes:
                raise ActionError(f"unbekannte Szene: {name!r} (verfügbar: {sorted(scenes)})")
            simulation.load_scene(scenes[name])
        case _:
            raise ActionError(f"unbekannte Aktion: {action!r}")


def _command_name(command: object) -> str:
    """Protokollname eines Commands für Meldungen.

    >>> _command_name(SetLeftDriveSpeed(1)), _command_name(Drive(1))
    ('setLeftDriveSpeed', 'drive')
    """
    return next(name for name, (kind, _) in COMMANDS.items() if isinstance(command, kind))


@dataclass(frozen=True)
class Outcome:
    """Ergebnis einer Browser-Nachricht.

    ``reply`` geht nur an den Absender (``pong``/``error``). ``changed`` heisst:
    Der Zustand wurde verändert, alle Browser erhalten einen neuen Snapshot.

    >>> Outcome(None, True)
    Outcome(reply=None, changed=True)
    """

    reply: Message | None
    changed: bool


def handle_client_message(
    raw: str, simulation: Simulation, scenes: Mapping[str, Scene], server_time: float
) -> Outcome:
    """Verarbeitet eine Textnachricht des Browsers vollständig und synchron (R1).

    >>> sim = Simulation(example_scene()); scenes = scene_catalog(sim.initial_scene)
    >>> handle_client_message('{"type": "ping", "id": 7}', sim, scenes, 12.5)
    Outcome(reply={'type': 'pong', 'id': 7, 'server_time': 12.5}, changed=False)
    >>> handle_client_message('{"type": "remove_object", "id": "mauer"}', sim, scenes, 0.0)
    Outcome(reply=None, changed=True)
    >>> handle_client_message('{"type": "drive"}', sim, scenes, 0.0).reply
    {'type': 'error', 'message': "unbekannter Nachrichtentyp: 'drive'"}
    >>> handle_client_message("kaputt", sim, scenes, 0.0).reply
    {'type': 'error', 'message': 'ungültige Nachricht: JSON-Objekt erwartet'}
    >>> handle_client_message('{"type": "remove_object", "id": "robot"}', sim, scenes, 0.0)
    Outcome(reply={'type': 'error', 'message': 'Der Robi kann nicht entfernt werden'}, changed=False)
    """
    try:
        message = parse_client_message(raw)
        if isinstance(message, Ping):
            return Outcome(pong_message(message.id, server_time), changed=False)
        apply_action(simulation, message, scenes)
    except (MessageError, ActionError) as exc:
        return Outcome(error_message(str(exc)), changed=False)
    return Outcome(None, changed=True)
