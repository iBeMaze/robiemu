"""OQ-27 (Prompt 029): Die Original-Referenzdateien bleiben ausserhalb des Repositories.

Fehlen sie, wird übersprungen. Sind sie vorhanden, aber verändert, schlägt dieser
Test mit verständlicher Meldung fehl (die Kompatibilitätstests ebenfalls).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_original_reference_files_are_unchanged(robi_reference_check) -> None:
    problem = robi_reference_check()
    if problem is None:
        return
    kind, message = problem
    if kind == "fehlt":
        pytest.skip(message)
    pytest.fail(message, pytrace=False)


def test_reference_files_are_not_tracked_by_git() -> None:
    """Die Dateien des Dozenten werden nicht veröffentlicht (OQ-27)."""
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--", "references", "*RobiAPI.py", "*Verbindung.py"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("kein Git-Repository verfügbar")
    assert tracked == []
