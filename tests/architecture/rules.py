"""Prüfregeln für die Architektur (ADR-05) und die Doctest-Pflicht (F-07).

Die Regeln arbeiten auf Quelltext (AST) und sind dadurch selbst testbar.
"""

from __future__ import annotations

import ast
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


def definitions_without_doctest(source: str) -> list[str]:
    """Liefert Funktionen, Methoden und Klassen ohne ``>>>`` im Docstring.

    Private Definitionen (``_name``) sind eingeschlossen (F-07).

    >>> src = "def a():\\n    '>>> 1'\\ndef _b():\\n    'Text'\\nclass C:\\n    def m(self): pass"
    >>> definitions_without_doctest(src)
    ['_b', 'C', 'C.m']
    """
    missing = []

    def visit(nodes: list[ast.stmt], prefix: str) -> None:
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{node.name}"
                if ">>>" not in (ast.get_docstring(node) or ""):
                    missing.append(name)
                visit(node.body, f"{name}.")

    visit(ast.parse(source).body, "")
    return missing


def python_files(root: Path) -> list[Path]:
    """Alle Python-Dateien unterhalb von ``root``, sortiert.

    >>> any(p.name == "config.py" for p in python_files(SRC))
    True
    """
    return sorted(root.rglob("*.py"))
