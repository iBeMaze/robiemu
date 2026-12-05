"""RobiEmu – Emulator für den Schulroboter Robi der OST.

Architektur (MVC, siehe ``docs/architecture.md``):

* ``robiemu.model``       – Simulation (reines Python, framework-frei)
* ``robiemu.controller``  – TCP-Controller (Steuerprogramme) und Web-Controller (Browser)
* ``robiemu.view``        – statische Web-Oberfläche (HTML, CSS, Vanilla JS)
* ``robiemu.app``         – Composition Root
"""

__version__ = "0.1.0"
