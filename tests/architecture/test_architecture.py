"""Architekturtests: Abhängigkeitsregel des Models (ADR-05) und Doctest-Pflicht (F-07)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("arch_rules", Path(__file__).with_name("rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)  # type: ignore[union-attr]

MODEL = rules.SRC / "model"


def _relative(path: Path) -> str:
    return path.relative_to(rules.SRC).as_posix()


def test_model_package_exists() -> None:
    assert (MODEL / "__init__.py").is_file()


@pytest.mark.parametrize("path", rules.python_files(MODEL), ids=_relative)
def test_model_imports_only_allowed_modules(path: Path) -> None:
    package = "robiemu." + ".".join(path.relative_to(rules.SRC).with_suffix("").parts[:-1])
    assert rules.model_import_violations(path.read_text(encoding="utf-8"), package) == []


def test_import_rule_detects_violations() -> None:
    """Gegenprobe: Die Regel erkennt Framework-, Netzwerk- und Controller-Importe."""
    bad = "import fastapi\nimport socket\nfrom ..controller import commands\n"
    assert rules.model_import_violations(bad) == ["fastapi", "socket", "robiemu.controller"]


BUSINESS_FILES = [
    p for p in rules.python_files(rules.SRC) if _relative(p) not in rules.DOCTEST_EXEMPT
]


@pytest.mark.parametrize("path", BUSINESS_FILES, ids=_relative)
def test_business_logic_has_doctests(path: Path) -> None:
    assert rules.definitions_without_doctest(path.read_text(encoding="utf-8")) == []


def test_doctest_rule_detects_missing_doctests() -> None:
    """Gegenprobe: Auch private Funktionen und Methoden ohne Doctest werden gemeldet."""
    source = "def _helper():\n    'nur Text'\nclass K:\n    '>>> 1\\n    1'\n    def m(self): pass\n"
    assert rules.definitions_without_doctest(source) == ["_helper", "K.m"]


def test_doctest_rule_checks_conditional_blocks() -> None:
    """Gegenprobe F-11: Definitionen in if-/try-Blöcken werden ebenfalls geprüft."""
    source = "import sys\nif sys.platform:\n    def a(): pass\ntry:\n    def b(): pass\nfinally:\n    def c(): pass\n"
    assert rules.definitions_without_doctest(source) == ["a", "b", "c"]


def test_doctest_rule_requires_real_example() -> None:
    """Gegenprobe F-12: '>>>' im Fliesstext ist kein Doctest-Beispiel."""
    source = "def f():\n    'Vergleich: a >>> b'\n"
    assert rules.definitions_without_doctest(source) == ["f"]


def test_exempt_modules_exist() -> None:
    """Die Ausnahmeliste enthält nur existierende Module (keine veralteten Einträge)."""
    for name in rules.DOCTEST_EXEMPT:
        assert (rules.SRC / name).is_file(), name
