"""Prüfregeln für die Architektur (ADR-05) und die Doctest-Pflicht (F-07).

Die Regeln arbeiten auf Quelltext (AST) und sind dadurch selbst testbar.
"""

from __future__ import annotations

import ast
import doctest
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "robiemu"

# Standardmodule, die das Model trotzdem nicht verwenden darf (ADR-05):
# Netzwerk, Nebenläufigkeit, Uhr, Zufall, Prozesse, Dateisystem-I/O-Frameworks.
FORBIDDEN_STDLIB = frozenset({
    "asyncio", "socket", "socketserver", "selectors", "ssl", "threading",
    "multiprocessing", "concurrent", "subprocess", "time", "datetime",
    "random", "http", "urllib",
})

# I/O-Einstiegspunkte ohne Business-Logik, durch Integrationstests abgedeckt
# (abschliessende Ausnahmeliste, test_strategy.md §7).
DOCTEST_EXEMPT = frozenset({
    "__main__.py",                # Start von uvicorn
    "app.py",                     # Composition Root
    "controller/web/app.py",      # FastAPI-Routen / WebSocket-Handler
    "controller/tcp/server.py",   # asyncio-TCP-Server (Logik in protocol/session)
    "runtime.py",                 # Sim-Loop, TCP-Start, Headless-Betrieb (Logik in realtime)
})


def imported_modules(source: str, package: str) -> list[str]:
    """Liefert alle importierten Module (absolute Namen) eines Quelltexts.

    ``package`` ist das Paket des Moduls; relative Importe werden aufgelöst.

    >>> imported_modules("import os, json\\nfrom math import pi", "robiemu.model")
    ['os', 'json', 'math']
    >>> imported_modules("from . import geometry\\nfrom ..controller import x", "robiemu.model")
    ['robiemu.model', 'robiemu.controller']
    """
    names = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - node.level + 1]
                names.append(".".join(base + ([node.module] if node.module else [])))
            else:
                names.append(node.module or "")
    return names


def model_import_violations(source: str, package: str = "robiemu.model") -> list[str]:
    """Liefert die im Model unzulässigen Importe eines Quelltexts.

    Erlaubt: Standardbibliothek (ausser FORBIDDEN_STDLIB) und ``robiemu.model``.

    >>> model_import_violations("import math\\nfrom dataclasses import dataclass")
    []
    >>> model_import_violations("import fastapi\\nfrom asyncio import sleep\\nimport time")
    ['fastapi', 'asyncio', 'time']
    >>> model_import_violations("from ..controller.web import app\\nfrom . import geometry")
    ['robiemu.controller.web']
    """
    violations = []
    for name in imported_modules(source, package):
        top = name.split(".")[0]
        if name == "robiemu.model" or name.startswith("robiemu.model."):
            continue
        if top == "__future__":
            continue
        if top == "robiemu" or top not in sys.stdlib_module_names or top in FORBIDDEN_STDLIB:
            violations.append(name)
    return violations


_BLOCK_FIELDS = ("body", "orelse", "finalbody", "handlers", "cases")


def has_doctest_example(docstring: str | None) -> bool:
    """Prüft, ob ein Docstring mindestens ein ausführbares Doctest-Beispiel enthält (F-12).

    >>> has_doctest_example(">>> 1 + 1\\n2")
    True
    >>> has_doctest_example("Vergleich: a >>> b ist kein Beispiel")
    False
    >>> has_doctest_example(None)
    False
    """
    return bool(docstring) and bool(doctest.DocTestParser().get_examples(docstring))


def definitions_without_doctest(source: str) -> list[str]:
    """Liefert Funktionen, Methoden und Klassen ohne ausführbares Doctest-Beispiel.

    Private Definitionen (``_name``) sind eingeschlossen (F-07). Durchsucht
    werden alle Anweisungsblöcke, auch ``if``, ``try``, ``with`` usw. (F-11).

    >>> src = "def a():\\n    '>>> 1'\\ndef _b():\\n    'Text'\\nclass C:\\n    def m(self): pass"
    >>> definitions_without_doctest(src)
    ['_b', 'C', 'C.m']
    >>> definitions_without_doctest("if True:\\n    def x(): pass\\ntry:\\n    def y(): pass\\nexcept E:\\n    def z(): pass")
    ['x', 'y', 'z']
    """
    missing: list[str] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for field in _BLOCK_FIELDS:
            children = getattr(node, field, None)
            for child in children if isinstance(children, list) else []:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    name = f"{prefix}{child.name}"
                    if not has_doctest_example(ast.get_docstring(child)):
                        missing.append(name)
                    visit(child, f"{name}.")
                else:
                    visit(child, prefix)

    visit(ast.parse(source), "")
    return missing


def python_files(root: Path) -> list[Path]:
    """Alle Python-Dateien unterhalb von ``root``, sortiert.

    >>> any(p.name == "config.py" for p in python_files(SRC))
    True
    """
    return sorted(root.rglob("*.py"))
