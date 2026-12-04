#!/usr/bin/env python3
"""Automatische Erfassung von Benutzerprompts im Prompt-Tagebuch.

Dieses Skript wird von Claude Code als ``UserPromptSubmit``-Hook aufgerufen.
Es liest das Hook-Ereignis (JSON) von ``stdin`` und haengt den Prompt
unveraendert und fortlaufend nummeriert an ``docs/prompt_diary.md`` an.

Grundsaetze:

* **Nummerierung**: Die naechste Nummer wird aus dem Tagebuch selbst
  bestimmt (hoechste vorhandene Nummer + 1). Dadurch bleibt sie ueber
  beliebig viele Sessions hinweg konsistent, ohne separate Zustandsdatei.
* **Duplikate**: Ein Prompt wird nicht erneut erfasst, wenn der letzte
  Eintrag aus derselben Session stammt, denselben Text hat und weniger als
  ``DUPLICATE_WINDOW_SECONDS`` zurueckliegt (z. B. doppelt ausgeloester Hook).
* **Unveraenderlichkeit**: Jeder Eintrag speichert den SHA-256-Hash des
  Originalprompts. ``--verify`` prueft, dass kein Originalprompt
  nachtraeglich veraendert wurde.
* **Robustheit**: Der Hook blockiert niemals einen Prompt; Fehler werden
  auf ``stderr`` gemeldet und der Exit-Code ist immer 0.

Aufruf::

    prompt_diary.py            # Hook-Modus (JSON auf stdin)
    prompt_diary.py --verify   # Integritaet des Tagebuchs pruefen
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DIARY_RELATIVE_PATH = Path("docs") / "prompt_diary.md"
DUPLICATE_WINDOW_SECONDS = 60
PENDING = "_ausstehend_"
TITLE_PLACEHOLDER = "(Kurztitel ausstehend)"

DIARY_HEADER = """\
# Prompt-Tagebuch RobiEmu

Dieses Tagebuch dokumentiert jeden Prompt des Benutzers **vollstaendig,
unveraendert und fortlaufend nummeriert** – auch ueber mehrere
Claude-Code-Sessions hinweg.

- Neue Eintraege werden automatisch durch den `UserPromptSubmit`-Hook
  `.claude/hooks/prompt_diary.py` angelegt.
- Die Abschnitte ab «Ziel des Prompts» ergaenzt Claude nach der Bearbeitung.
- Der Abschnitt «Manuelle Verifikation durch den Benutzer» wird
  ausschliesslich vom Benutzer ausgefuellt.
- Der Abschnitt «Originalprompt» darf nachtraeglich **nie** veraendert
  werden. Pruefung: `python3 .claude/hooks/prompt_diary.py --verify`
- Der HTML-Kommentar `prompt-meta` jedes Eintrags dient der
  Duplikaterkennung und Integritaetspruefung und darf nicht entfernt werden.
"""

SECTIONS_AFTER_PROMPT = (
    "Ziel des Prompts",
    "Umsetzung durch die KI",
    "Betroffene Dateien",
    "Tests und Testergebnisse",
    "Fehler, Halluzinationen und fehlgeschlagene Lösungsansätze",
    "Korrekturen und Erkenntnisse",
)
USER_SECTION = "Manuelle Verifikation durch den Benutzer"

_HEADING_RE = re.compile(r"^## Prompt (\d+)\b", re.MULTILINE)
_META_RE = re.compile(r"<!-- prompt-meta: (\{.*?\}) -->")


@dataclass(frozen=True)
class EntryMeta:
    """Maschinenlesbare Metadaten eines Tagebucheintrags."""

    number: int
    sha256: str
    session: str
    recorded: datetime


def prompt_hash(prompt: str) -> str:
    """Liefert den SHA-256-Hash (hex) eines Prompts.

    >>> prompt_hash("abc")[:16]
    'ba7816bf8f01cfea'
    >>> prompt_hash("abc") == prompt_hash("abc")
    True
    """
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def code_fence_for(text: str) -> str:
    """Liefert einen Backtick-Zaun, der laenger ist als jede Backtick-Folge im Text.

    So kann ein beliebiger Prompt unveraendert in einen Markdown-Codeblock
    eingebettet werden.

    >>> code_fence_for("kein code")
    '```'
    >>> code_fence_for("```python\\nprint(1)\\n```")
    '````'
    >>> code_fence_for("a ````` b")
    '``````'
    """
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    return "`" * max(3, longest + 1)


def next_prompt_number(diary_text: str) -> int:
    """Bestimmt die naechste freie Promptnummer aus dem Tagebuchtext.

    >>> next_prompt_number("")
    1
    >>> next_prompt_number("## Prompt 001 – A\\n...\\n## Prompt 002 – B\\n")
    3
    >>> next_prompt_number("## Prompt 010 – X\\n## Prompt 004 – Y\\n")
    11
    """
    numbers = [int(match) for match in _HEADING_RE.findall(diary_text)]
    return max(numbers, default=0) + 1


def parse_entry_metas(diary_text: str) -> list[EntryMeta]:
    """Liest alle ``prompt-meta``-Kommentare des Tagebuchs in Dateireihenfolge.

    >>> text = ('<!-- prompt-meta: {"number": 1, "sha256": "ab", '
    ...         '"session": "s1", "recorded": "2026-12-04T10:00:00+01:00"} -->')
    >>> meta = parse_entry_metas(text)[0]
    >>> (meta.number, meta.sha256, meta.session, meta.recorded.hour)
    (1, 'ab', 's1', 10)
    >>> parse_entry_metas("kein Eintrag")
    []
    """
    metas = []
    for raw in _META_RE.findall(diary_text):
        data = json.loads(raw)
        metas.append(
            EntryMeta(
                number=int(data["number"]),
                sha256=str(data["sha256"]),
                session=str(data["session"]),
                recorded=datetime.fromisoformat(data["recorded"]),
            )
        )
    return metas


def is_duplicate(
    last: EntryMeta | None,
    session: str,
    sha256: str,
    now: datetime,
    window_seconds: int = DUPLICATE_WINDOW_SECONDS,
) -> bool:
    """Prueft, ob ein Prompt ein Duplikat des zuletzt erfassten Eintrags ist.

    Duplikat bedeutet: gleiche Session, gleicher Text und zeitlicher Abstand
    kleiner als ``window_seconds``.

    >>> t0 = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> last = EntryMeta(1, "h", "s1", t0)
    >>> t_soon = datetime.fromisoformat("2026-12-04T10:00:05+01:00")
    >>> t_late = datetime.fromisoformat("2026-12-04T10:05:00+01:00")
    >>> is_duplicate(last, "s1", "h", t_soon)
    True
    >>> is_duplicate(last, "s1", "h", t_late)
    False
    >>> is_duplicate(last, "s2", "h", t_soon)
    False
    >>> is_duplicate(last, "s1", "other", t_soon)
    False
    >>> is_duplicate(None, "s1", "h", t_soon)
    False
    """
    if last is None:
        return False
    elapsed = (now - last.recorded).total_seconds()
    return (
        last.session == session
        and last.sha256 == sha256
        and 0 <= elapsed < window_seconds
    )


def render_entry(number: int, prompt: str, session: str, now: datetime) -> str:
    """Erzeugt den Markdown-Text eines neuen Tagebucheintrags.

    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> entry = render_entry(7, "Hallo Robi", "s1", now)
    >>> "## Prompt 007 – (Kurztitel ausstehend)" in entry
    True
    >>> "```text\\nHallo Robi\\n```" in entry
    True
    >>> "**Datum und Uhrzeit:** 2026-12-04 10:00:00 +0100" in entry
    True
    >>> extract_prompt(entry) == "Hallo Robi"
    True
    """
    meta = json.dumps(
        {
            "number": number,
            "sha256": prompt_hash(prompt),
            "session": session,
            "recorded": now.isoformat(timespec="seconds"),
        },
        ensure_ascii=False,
    )
    fence = code_fence_for(prompt)
    lines = [
        "",
        "---",
        "",
        f"## Prompt {number:03d} – {TITLE_PLACEHOLDER}",
        "",
        f"<!-- prompt-meta: {meta} -->",
        "",
        f"**Datum und Uhrzeit:** {now.strftime('%Y-%m-%d %H:%M:%S %z')}",
        "",
        "### Originalprompt",
        "",
        f"{fence}text",
        prompt,
        fence,
    ]
    for section in SECTIONS_AFTER_PROMPT:
        lines += ["", f"### {section}", "", PENDING]
    lines += ["", f"### {USER_SECTION}", "", f"{PENDING} (nur durch den Benutzer)", ""]
    return "\n".join(lines)


def extract_prompt(entry_text: str) -> str | None:
    """Extrahiert den Originalprompt exakt aus einem einzelnen Eintrag.

    >>> extract_prompt("### Originalprompt\\n\\n````text\\na ``` b\\n````\\n")
    'a ``` b'
    >>> extract_prompt("kein Prompt") is None
    True
    """
    match = re.search(r"### Originalprompt\n\n(`{3,})text\n", entry_text)
    if match is None:
        return None
    start = match.end()
    end = entry_text.find(f"\n{match.group(1)}\n", start)
    if end == -1:
        return None
    return entry_text[start:end]


def split_entries(diary_text: str) -> list[tuple[int, str]]:
    """Zerlegt das Tagebuch in ``(nummer, eintragstext)``-Paare.

    >>> split_entries("Kopf\\n## Prompt 001 – A\\nx\\n## Prompt 002 – B\\ny\\n")
    [(1, '## Prompt 001 – A\\nx\\n'), (2, '## Prompt 002 – B\\ny\\n')]
    """
    matches = list(_HEADING_RE.finditer(diary_text))
    bounds = [m.start() for m in matches] + [len(diary_text)]
    return [
        (int(m.group(1)), diary_text[bounds[i] : bounds[i + 1]])
        for i, m in enumerate(matches)
    ]


def verify_diary(diary_text: str) -> list[str]:
    """Prueft Nummerierung und Unveraendertheit aller Originalprompts.

    Liefert eine Liste von Fehlermeldungen (leer = alles in Ordnung).

    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> ok = render_entry(1, "A", "s", now) + render_entry(2, "B", "s", now)
    >>> verify_diary(ok)
    []
    >>> verify_diary(ok.replace("text\\nB\\n", "text\\nB!\\n"))
    ['Prompt 002: Originalprompt wurde veraendert (Hash stimmt nicht).']
    >>> verify_diary(render_entry(2, "B", "s", now))
    ['Nummerierung nicht fortlaufend: erwartet 001, gefunden 002.']
    """
    errors = []
    for expected, (number, entry) in enumerate(split_entries(diary_text), start=1):
        label = f"Prompt {number:03d}"
        if number != expected:
            errors.append(
                f"Nummerierung nicht fortlaufend: erwartet {expected:03d}, "
                f"gefunden {number:03d}."
            )
        metas = parse_entry_metas(entry)
        prompt = extract_prompt(entry)
        if not metas or prompt is None:
            errors.append(f"{label}: Metadaten oder Originalprompt fehlen.")
        elif metas[0].sha256 != prompt_hash(prompt):
            errors.append(f"{label}: Originalprompt wurde veraendert (Hash stimmt nicht).")
    return errors


def record_prompt(diary_path: Path, prompt: str, session: str, now: datetime) -> int | None:
    """Haengt einen Prompt an das Tagebuch an (prozesssicher via Dateisperre).

    Liefert die vergebene Nummer oder ``None``, falls es ein Duplikat war.

    >>> import tempfile
    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     path = Path(tmp) / "docs" / "diary.md"
    ...     first = record_prompt(path, "Hallo", "s1", now)
    ...     dup = record_prompt(path, "Hallo", "s1", now)
    ...     second = record_prompt(path, "Weiter", "s1", now)
    ...     text = path.read_text(encoding="utf-8")
    >>> (first, dup, second)
    (1, None, 2)
    >>> text.startswith("# Prompt-Tagebuch RobiEmu")
    True
    >>> verify_diary(text)
    []
    """
    diary_path.parent.mkdir(parents=True, exist_ok=True)
    with open(diary_path, "a+", encoding="utf-8", newline="") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            handle.seek(0)
            text = handle.read()
            metas = parse_entry_metas(text)
            last = metas[-1] if metas else None
            if is_duplicate(last, session, prompt_hash(prompt), now):
                return None
            number = next_prompt_number(text)
            if not text:
                handle.write(DIARY_HEADER)
            handle.write(render_entry(number, prompt, session, now))
            handle.flush()
            return number
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def diary_path_from_env() -> Path:
    """Bestimmt den Pfad des Tagebuchs.

    Reihenfolge: ``PROMPT_DIARY_PATH`` (fuer Tests), sonst
    ``$CLAUDE_PROJECT_DIR/docs/prompt_diary.md``, sonst relativ zum Skript.
    """
    override = os.environ.get("PROMPT_DIARY_PATH")
    if override:
        return Path(override)
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    root = Path(project_dir) if project_dir else Path(__file__).resolve().parents[2]
    return root / DIARY_RELATIVE_PATH


def run_hook(stdin_text: str) -> str:
    """Verarbeitet ein Hook-Ereignis und liefert die Ausgabe fuer Claude.

    Die Ausgabe auf ``stdout`` wird bei ``UserPromptSubmit`` als Kontext an
    Claude uebergeben und erinnert daran, den Eintrag zu vervollstaendigen.
    """
    event = json.loads(stdin_text)
    prompt = event.get("prompt", "")
    session = event.get("session_id", "unbekannt")
    number = record_prompt(diary_path_from_env(), prompt, session, datetime.now().astimezone())
    if number is None:
        return "Prompt-Tagebuch: Duplikat erkannt, kein neuer Eintrag angelegt."
    return (
        f"Prompt-Tagebuch: Dieser Prompt wurde als Prompt {number:03d} in "
        f"{DIARY_RELATIVE_PATH} erfasst. Ergaenze nach der Bearbeitung Kurztitel "
        "und Ergebnisabschnitte; den Originalprompt nicht veraendern."
    )


def main(argv: list[str]) -> int:
    """Einstiegspunkt fuer Hook- und Verifikationsmodus."""
    if "--verify" in argv:
        path = diary_path_from_env()
        errors = verify_diary(path.read_text(encoding="utf-8"))
        for error in errors:
            print(error, file=sys.stderr)
        print("OK" if not errors else f"{len(errors)} Fehler gefunden.")
        return 1 if errors else 0
    try:
        print(run_hook(sys.stdin.read()))
    except Exception as exc:  # Hook darf den Prompt nie blockieren.
        print(f"prompt_diary-Hook fehlgeschlagen: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
