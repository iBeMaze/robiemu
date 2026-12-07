"""Composition Root: setzt Model, Controller und View zusammen.

M9: Hier entsteht die **eine** Simulation der Webapp (Startszene aus
``--scene`` oder die Beispielszene). Der Web-Controller erhält sie zusammen
mit dem Szenenkatalog. Alle Browser sehen dieselbe Instanz; es gibt keine
Simulation pro Browser.

M10 startet im ``lifespan`` die bestehende :class:`robiemu.runtime.Runtime`
mit **derselben** Instanz (Sim-Loop und TCP-Server, ADR-17) und ergänzt den
periodischen Broadcast über ``app.state.hub``. In M9 laufen weder Sim-Loop
noch TCP-Server im Webserver; der Snapshot meldet ``tcp: null``.

I/O-Einstiegspunkt, durch Integrationstests abgedeckt.
"""

from __future__ import annotations

from fastapi import FastAPI

from robiemu.config import Settings
from robiemu.controller.web.actions import scene_catalog
from robiemu.controller.web.app import create_web_app
from robiemu.model.simulation import Simulation
from robiemu.runtime import load_scene


def create_app(settings: Settings, simulation: Simulation | None = None) -> FastAPI:
    """Erzeugt die vollständige Anwendung; ``simulation`` nur für Tests vorgeben."""
    if simulation is None:
        simulation = Simulation(load_scene(settings.scene_path))
    app = create_web_app(simulation, scene_catalog(simulation.initial_scene))
    app.state.settings = settings
    app.state.simulation = simulation
    return app
