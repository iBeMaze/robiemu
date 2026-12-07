"""Führt ein originales Robi-Steuerprogramm aus dem Notebook unverändert gegen RobiEmu aus (M10).

Aufruf (aus dem Projektverzeichnis, RobiEmu läuft bereits)::

    .venv/bin/python tools/run_robi_program.py pendeln 5
    .venv/bin/python tools/run_robi_program.py pendeln 1 --port 3000 --host localhost

Quelle ist die **Code-Zelle mit ``class Robi``** aus
``references/Robi4/Robi/RobiV0_Abgabe.ipynb`` (Abgabe des Benutzers). Das
Notebook, ``RobiAPI.py``, ``Verbindung.py`` und ``Sanduhr.py`` bleiben in
``references/`` (nicht im Repository, keine Veröffentlichung). Das Skript

1. prüft die SHA-256 der Referenzdateien (unverändert, sonst Abbruch),
2. führt den Quelltext der Zelle **unverändert** aus, wie Jupyter mit
   ``__name__ == "__main__"`` und den Referenzdateien im Suchpfad (dort liegen
   ``RobiAPI`` und ``Sanduhr``),
3. erzeugt ``Robi(host, port)`` und ruft die Methode mit den angegebenen
   Ganzzahl-Argumenten auf.

Anpassungen gegenüber dem Notebook betreffen **nur den Start**, nicht die
Steuerungslogik: Host und Port (Notebook-Standard ``localhost:3000`` im
``__main__``-Block, Konstruktor-Standard 2000) und die Argumente des
Methodenaufrufs (im Notebook auskommentiert, z. B. ``robi.pendeln (5)``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROBI_DIR = ROOT / "references" / "Robi4" / "Robi"
NOTEBOOK = ROBI_DIR / "RobiV0_Abgabe.ipynb"
REFERENCE_SHA256 = {
    "RobiAPI.py": "61e7f45deb88ad07c276fc3efaaa68b5c5085fda17b5908973bf0eec521eb48b",
    "Verbindung.py": "9e79e1aa9fd86d8b989c9b278bad1ee646c8d4e433e5ca3f24b25feba7784e59",
    "Sanduhr.py": "1be39c83d83ba0936a617fb086a6b194a600eb944158ebf4fc952fce85190d1a",
    "RobiV0_Abgabe.ipynb": "6533a5afd80d56158e67b1836b535d1b58af681d0da646fb0cd2b9a3ba9c1355",
}


def sha256(path: Path) -> str:
    """SHA-256 einer Datei als Hex-Text."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_references(robi_dir: Path = ROBI_DIR) -> None:
    """Bricht ab, wenn eine Referenzdatei fehlt oder verändert ist."""
    for name, expected in REFERENCE_SHA256.items():
        path = robi_dir / name
        if not path.exists():
            raise SystemExit(f"Referenzdatei fehlt: {path}")
        if sha256(path) != expected:
            raise SystemExit(f"Referenzdatei verändert (SHA-256 stimmt nicht): {path}")


def robi_cell_source(notebook: Path = NOTEBOOK) -> str:
    """Quelltext der Code-Zelle, die ``class Robi`` definiert (unverändert)."""
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    sources = ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"]
    matches = [source for source in sources if "class Robi" in source]
    if len(matches) != 1:
        raise SystemExit(f"erwartet genau eine Zelle mit 'class Robi', gefunden: {len(matches)}")
    return matches[0]


def load_robi_class(robi_dir: Path = ROBI_DIR, notebook: Path = NOTEBOOK) -> type:
    """Führt die Notebook-Zelle aus und liefert die Klasse ``Robi``."""
    check_references(robi_dir)
    source = robi_cell_source(notebook)
    sys.path.insert(0, str(robi_dir))                  # RobiAPI, Verbindung, Sanduhr aus references/
    namespace: dict = {"__name__": "__main__"}          # wie in Jupyter
    exec(compile(source, f"{notebook.name}[class Robi]", "exec"), namespace)
    return namespace["Robi"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("method", help="Methode der Klasse Robi, z. B. pendeln")
    parser.add_argument("args", nargs="*", type=int, help="Ganzzahl-Argumente, z. B. 5")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=3000)
    options = parser.parse_args(argv)
    robi_class = load_robi_class()
    cell = robi_cell_source()
    print(f"Quelle: {NOTEBOOK.relative_to(ROOT)} (SHA-256 {REFERENCE_SHA256[NOTEBOOK.name][:12]}…), "
          f"Zelle 'class Robi' (SHA-256 {hashlib.sha256(cell.encode()).hexdigest()[:12]}…), "
          f"Aufruf Robi({options.host!r}, {options.port}).{options.method}({', '.join(map(str, options.args))})",
          flush=True)
    robi = robi_class(options.host, options.port)
    getattr(robi, options.method)(*options.args)
    print("Programm beendet.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
