"""Model: Simulation des Robi und seiner Umgebung.

Regeln (ADR-05, ADR-15, durchgesetzt durch ``tests/architecture``):

* nur Standardbibliothek; kein ``asyncio``, ``socket``, ``time``, ``random`` usw.
* keine Abhängigkeit zu Controller, View oder Runtime
* keine Uhr: die Zeit wird als ``dt`` übergeben
* SI-Einheiten (m, s, rad), mathematisches Koordinatensystem

Die Module folgen ab Meilenstein M1 (siehe ``docs/implementation_plan.md``).
"""
