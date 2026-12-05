#!/usr/bin/env python3
"""Automatische Erfassung von Benutzerprompts im Prompt-Tagebuch.

Dieses Skript wird von Claude Code als ``UserPromptSubmit``-Hook aufgerufen.
Es liest das Hook-Ereignis (JSON) von ``stdin`` und haengt den Prompt
unveraendert und fortlaufend nummeriert an ``docs/prompt_diary.md`` an.

Grundsaetze:

* **Nummerierung**: Die naechste Nummer wird aus dem Tagebuch selbst
  bestimmt (hoechste vorhandene Nummer + 1). Dadurch bleibt sie ueber
  beliebig viele Sessions hinweg konsistent, ohne separate Zustandsdatei.
* **Vollstaendigkeit**: Jeder Aufruf erzeugt genau einen Eintrag. Es gibt
  keine Duplikaterkennung; auch absichtlich wiederholte Prompts werden
  dokumentiert (Entscheid Prompt 005, F-09).
* **Robustes Parsen**: Ueberschriften und Metadaten werden nur *ausserhalb*
  von Markdown-Codebloecken ausgewertet. Inhalte eines Originalprompts
  koennen Nummerierung und Pruefung daher nicht verfaelschen (F-10).
* **Unveraenderlichkeit**: Jeder Eintrag speichert den SHA-256-Hash des
  Originalprompts. ``--verify`` prueft, dass kein Originalprompt
  nachtraeglich veraendert wurde.
* **Plattformunabhaengig**: Dateisperre ueber ``fcntl`` (POSIX) bzw.
  ``msvcrt`` (Windows) (F-08).
* **Robustheit**: Der Hook blockiert niemals einen Prompt; Fehler werden
  auf ``stderr`` gemeldet und der Exit-Code ist im Hook-Modus immer 0.

Aufruf::

    prompt_diary.py            # Hook-Modus (JSON auf stdin)
    prompt_diary.py --verify   # Integritaet des Tagebuchs pruefen
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import IO

DIARY_RELATIVE_PATH = Path("docs") / "prompt_diary.md"
PENDING = "_ausstehend_"
TITLE_PLACEHOLDER = "(Kurztitel ausstehend)"
META_PREFIX = "<!-- prompt-meta: "
META_SUFFIX = " -->"
PROMPT_SECTION = "### Originalprompt"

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
  Integritaetspruefung und darf nicht entfernt werden.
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

_HEADING_RE = re.compile(r"## Prompt (\d+)\b")
_FENCE_OPEN_RE = re.compile(r" {0,3}(`{3,}|~{3,})")


@dataclass(frozen=True)
class EntryMeta:
    """Maschinenlesbare Metadaten eines Tagebucheintrags.

    >>> meta = EntryMeta(1, "ab", "s1", datetime.fromisoformat("2026-12-04T10:00:00+01:00"))
    >>> (meta.number, meta.sha256, meta.session)
    (1, 'ab', 's1')
    """

    number: int
    sha256: str
    session: str
    recorded: datetime


@dataclass(frozen=True)
class Line:
    """Eine Zeile des Tagebuchs mit Startposition und Codeblock-Zugehoerigkeit.

    ``in_code`` ist ``True`` fuer Zeilen innerhalb eines Codeblocks
    einschliesslich der Zaun-Zeilen selbst.

    >>> Line(0, "## Prompt 001", False).text
    '## Prompt 001'
    """

    offset: int
    text: str
    in_code: bool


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


def _fence_opener(line: str) -> str | None:
    """Liefert den Zaun (z. B. ``'````'``), falls ``line`` einen Codeblock oeffnet.

    >>> _fence_opener("````text")
    '````'
    >>> _fence_opener("~~~")
    '~~~'
    >>> _fence_opener("text ```") is None
    True
    """
    match = _FENCE_OPEN_RE.match(line)
    return match.group(1) if match else None


def _closes_fence(line: str, fence: str) -> bool:
    """Prueft, ob ``line`` den mit ``fence`` geoeffneten Codeblock schliesst.

    Gemaess CommonMark: gleiches Zeichen, mindestens gleiche Laenge, keine
    weiteren Zeichen ausser Leerraum.

    >>> _closes_fence("````", "````")
    True
    >>> _closes_fence("```", "````")
    False
    >>> _closes_fence("````text", "````")
    False
    >>> _closes_fence("~~~~", "```")
    False
    """
    stripped = line.strip()
    return (
        len(stripped) >= len(fence)
        and set(stripped) == {fence[0]}
        and len(line) - len(line.lstrip(" ")) <= 3
    )


def _scan(text: str) -> tuple[list[Line], str | None]:
    """Zerlegt Text in Zeilen; liefert zusaetzlich einen offen gebliebenen Zaun.

    >>> _scan("a\\n```\\nb\\n")[1]
    '```'
    >>> _scan("a\\n```\\nb\\n```\\n")[1] is None
    True
    """
    lines: list[Line] = []
    fence: str | None = None
    offset = 0
    for raw in text.split("\n"):
        if fence is None:
            fence = _fence_opener(raw)
            lines.append(Line(offset, raw, fence is not None))
        else:
            lines.append(Line(offset, raw, True))
            if _closes_fence(raw, fence):
                fence = None
        offset += len(raw) + 1
    if lines and lines[-1].text == "" and lines[-1].offset == len(text):
        lines.pop()
    return lines, fence


def scan_lines(text: str) -> list[Line]:
    """Zerlegt Text in Zeilen und markiert, welche in einem Codeblock liegen.

    >>> lines = scan_lines("## A\\n```\\n## B\\n```\\n## C\\n")
    >>> [(line.text, line.in_code) for line in lines]
    [('## A', False), ('```', True), ('## B', True), ('```', True), ('## C', False)]
    >>> [line.offset for line in lines]
    [0, 5, 9, 14, 18]
    >>> [line.in_code for line in scan_lines("````\\n```\\n## X\\n````\\n")]
    [True, True, True, True]
    """
    return _scan(text)[0]


def _heading_number(line: Line) -> int | None:
    """Liefert die Promptnummer einer Eintragsueberschrift ausserhalb von Code.

    >>> _heading_number(Line(0, "## Prompt 007 – Titel", False))
    7
    >>> _heading_number(Line(0, "## Prompt 007 – Titel", True)) is None
    True
    >>> _heading_number(Line(0, "### Prompt 007", False)) is None
    True
    """
    if line.in_code:
        return None
    match = _HEADING_RE.match(line.text)
    return int(match.group(1)) if match else None


def next_prompt_number(diary_text: str) -> int:
    """Bestimmt die naechste freie Promptnummer aus dem Tagebuchtext.

    Ueberschriften innerhalb von Codebloecken (z. B. im Originalprompt)
    werden ignoriert.

    >>> next_prompt_number("")
    1
    >>> next_prompt_number("## Prompt 001 – A\\n...\\n## Prompt 002 – B\\n")
    3
    >>> next_prompt_number("## Prompt 010 – X\\n## Prompt 004 – Y\\n")
    11
    >>> next_prompt_number("## Prompt 001 – A\\n````text\\n## Prompt 042\\n````\\n")
    2
    """
    numbers = [n for n in map(_heading_number, scan_lines(diary_text)) if n is not None]
    return max(numbers, default=0) + 1


def split_entries(diary_text: str) -> list[tuple[int, str]]:
    """Zerlegt das Tagebuch in ``(nummer, eintragstext)``-Paare.

    >>> split_entries("Kopf\\n## Prompt 001 – A\\nx\\n## Prompt 002 – B\\ny\\n")
    [(1, '## Prompt 001 – A\\nx\\n'), (2, '## Prompt 002 – B\\ny\\n')]
    >>> len(split_entries("## Prompt 001 – A\\n```text\\n## Prompt 9\\n```\\n"))
    1
    """
    headings = [
        (number, line.offset)
        for line in scan_lines(diary_text)
        if (number := _heading_number(line)) is not None
    ]
    bounds = [offset for _, offset in headings] + [len(diary_text)]
    return [
        (number, diary_text[bounds[i] : bounds[i + 1]])
        for i, (number, _) in enumerate(headings)
    ]


def parse_meta(line: str) -> EntryMeta:
    """Parst eine ``prompt-meta``-Kommentarzeile.

    Wirft ``ValueError`` bei falschem Format oder fehlenden Feldern.

    >>> meta = parse_meta('<!-- prompt-meta: {"number": 1, "sha256": "ab", '
    ...                   '"session": "s1", "recorded": "2026-12-04T10:00:00+01:00"} -->')
    >>> (meta.number, meta.sha256, meta.recorded.hour)
    (1, 'ab', 10)
    >>> parse_meta('<!-- prompt-meta: {"number": 9} -->')
    Traceback (most recent call last):
    ...
    ValueError: ungueltige prompt-meta: fehlendes Feld 'sha256'
    >>> parse_meta("kein Kommentar")
    Traceback (most recent call last):
    ...
    ValueError: ungueltige prompt-meta: kein prompt-meta-Kommentar
    """
    if not (line.startswith(META_PREFIX) and line.endswith(META_SUFFIX)):
        raise ValueError("ungueltige prompt-meta: kein prompt-meta-Kommentar")
    try:
        data = json.loads(line[len(META_PREFIX) : -len(META_SUFFIX)])
        return EntryMeta(
            number=int(data["number"]),
            sha256=str(data["sha256"]),
            session=str(data["session"]),
            recorded=datetime.fromisoformat(data["recorded"]),
        )
    except KeyError as exc:
        raise ValueError(f"ungueltige prompt-meta: fehlendes Feld {exc}") from None
    except (TypeError, ValueError) as exc:
        raise ValueError(f"ungueltige prompt-meta: {exc}") from None


def entry_meta(entry_text: str) -> EntryMeta:
    """Liest die Metadaten eines Eintrags.

    Der ``prompt-meta``-Kommentar muss die erste nicht-leere Zeile nach der
    Ueberschrift sein und ausserhalb eines Codeblocks stehen.

    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> entry_meta(render_entry(3, "Hallo", "s", now).lstrip("\\n-")).number
    3
    >>> entry_meta("## Prompt 001 – A\\n\\nText")
    Traceback (most recent call last):
    ...
    ValueError: ungueltige prompt-meta: kein prompt-meta-Kommentar
    """
    body = [line for line in scan_lines(entry_text)[1:] if line.text.strip()]
    if not body or body[0].in_code:
        raise ValueError("ungueltige prompt-meta: kein prompt-meta-Kommentar")
    return parse_meta(body[0].text)


def extract_prompt(entry_text: str) -> str | None:
    """Extrahiert den Originalprompt exakt aus einem einzelnen Eintrag.

    Gesucht wird die erste Ueberschrift «Originalprompt» ausserhalb von Code,
    gefolgt von einer Leerzeile und dem Codeblock mit dem Prompt.

    >>> extract_prompt("### Originalprompt\\n\\n````text\\na ``` b\\n````\\n")
    'a ``` b'
    >>> extract_prompt("### Originalprompt\\n\\n```text\\n\\n```\\n")
    ''
    >>> extract_prompt("kein Prompt") is None
    True
    """
    lines = scan_lines(entry_text)
    for i, line in enumerate(lines):
        if line.in_code or line.text != PROMPT_SECTION:
            continue
        if i + 2 >= len(lines) or lines[i + 1].text != "":
            return None
        opener = lines[i + 2]
        fence = _fence_opener(opener.text)
        if fence is None or opener.text != f"{fence}text":
            return None
        start = opener.offset + len(opener.text) + 1
        for closer in lines[i + 3 :]:
            if _closes_fence(closer.text, fence):
                return entry_text[start : closer.offset - 1] if closer.offset > start else ""
        return None
    return None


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
        f"{META_PREFIX}{meta}{META_SUFFIX}",
        "",
        f"**Datum und Uhrzeit:** {now.strftime('%Y-%m-%d %H:%M:%S %z')}",
        "",
        PROMPT_SECTION,
        "",
        f"{fence}text",
        prompt,
        fence,
    ]
    for section in SECTIONS_AFTER_PROMPT:
        lines += ["", f"### {section}", "", PENDING]
    lines += ["", f"### {USER_SECTION}", "", f"{PENDING} (nur durch den Benutzer)", ""]
    return "\n".join(lines)


def verify_entry(expected: int, number: int, entry: str) -> list[str]:
    """Prueft einen einzelnen Eintrag; liefert Fehlermeldungen (leer = OK).

    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> ok = render_entry(1, "A", "s", now).lstrip("\\n-")
    >>> verify_entry(1, 1, ok)
    []
    >>> verify_entry(1, 1, ok.replace("text\\nA\\n", "text\\nB\\n"))
    ['Prompt 001: Originalprompt wurde veraendert (Hash stimmt nicht).']
    >>> verify_entry(1, 1, ok.replace('"number": 1', '"number": 5'))
    ['Prompt 001: Nummer in prompt-meta (5) passt nicht zur Ueberschrift.']
    """
    label = f"Prompt {number:03d}"
    errors = []
    if number != expected:
        errors.append(
            f"Nummerierung nicht fortlaufend: erwartet {expected:03d}, gefunden {number:03d}."
        )
    try:
        meta = entry_meta(entry)
    except ValueError as exc:
        return errors + [f"{label}: {exc}."]
    prompt = extract_prompt(entry)
    if prompt is None:
        errors.append(f"{label}: Originalprompt fehlt oder ist falsch formatiert.")
    elif meta.sha256 != prompt_hash(prompt):
        errors.append(f"{label}: Originalprompt wurde veraendert (Hash stimmt nicht).")
    if meta.number != number:
        errors.append(f"{label}: Nummer in prompt-meta ({meta.number}) passt nicht zur Ueberschrift.")
    return errors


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
    >>> verify_diary(render_entry(1, "## Prompt 042 – fake", "s", now))
    []
    >>> verify_diary(render_entry(1, "A", "s", now) + "\\n```\\noffen\\n")
    ['Nicht geschlossener Codeblock (```) – folgende Eintraege waeren unsichtbar.']
    """
    errors = []
    open_fence = _scan(diary_text)[1]
    if open_fence is not None:
        errors.append(
            f"Nicht geschlossener Codeblock ({open_fence}) – folgende Eintraege waeren unsichtbar."
        )
    for expected, (number, entry) in enumerate(split_entries(diary_text), start=1):
        errors += verify_entry(expected, number, entry)
    return errors


@contextmanager
def exclusive_lock(handle: IO[str]) -> Iterator[None]:
    """Sperrt eine geoeffnete Datei exklusiv, plattformunabhaengig.

    POSIX: ``fcntl.flock``; Windows: ``msvcrt.locking`` auf das erste Byte.
    Die Module werden erst hier importiert, damit ein Importfehler vom
    Fehlerbehandler in :func:`main` erfasst wird.

    >>> import tempfile
    >>> with tempfile.TemporaryFile("a+") as f:
    ...     with exclusive_lock(f):
    ...         _ = f.write("x")
    ...     _ = f.seek(0)
    ...     f.read()
    'x'
    """
    try:
        import fcntl
    except ImportError:
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return
    fcntl.flock(handle, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(handle, fcntl.LOCK_UN)


def record_prompt(diary_path: Path, prompt: str, session: str, now: datetime) -> int:
    """Haengt einen Prompt an das Tagebuch an (prozesssicher via Dateisperre).

    Liefert die vergebene Nummer. Jeder Aufruf erzeugt einen Eintrag, auch
    bei identischem Prompt.

    >>> import tempfile
    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     path = Path(tmp) / "docs" / "diary.md"
    ...     numbers = [record_prompt(path, p, "s1", now) for p in ("Hallo", "Hallo", "Weiter")]
    ...     text = path.read_text(encoding="utf-8")
    >>> numbers
    [1, 2, 3]
    >>> text.startswith("# Prompt-Tagebuch RobiEmu")
    True
    >>> verify_diary(text)
    []
    """
    diary_path.parent.mkdir(parents=True, exist_ok=True)
    with open(diary_path, "a+", encoding="utf-8", newline="") as handle:
        with exclusive_lock(handle):
            handle.seek(0)
            text = handle.read()
            number = next_prompt_number(text)
            if not text:
                handle.write(DIARY_HEADER)
            handle.write(render_entry(number, prompt, session, now))
            handle.flush()
            return number


def diary_path_from_env(environ: dict[str, str] | None = None) -> Path:
    """Bestimmt den Pfad des Tagebuchs.

    Reihenfolge: ``PROMPT_DIARY_PATH`` (fuer Tests), sonst
    ``$CLAUDE_PROJECT_DIR/docs/prompt_diary.md``, sonst relativ zum Skript.

    >>> diary_path_from_env({"PROMPT_DIARY_PATH": "/tmp/d.md"}).as_posix()
    '/tmp/d.md'
    >>> diary_path_from_env({"CLAUDE_PROJECT_DIR": "/proj"}).as_posix()
    '/proj/docs/prompt_diary.md'
    >>> diary_path_from_env({}).parts[-2:]
    ('docs', 'prompt_diary.md')
    """
    env = os.environ if environ is None else environ
    override = env.get("PROMPT_DIARY_PATH")
    if override:
        return Path(override)
    project_dir = env.get("CLAUDE_PROJECT_DIR")
    root = Path(project_dir) if project_dir else Path(__file__).resolve().parents[2]
    return root / DIARY_RELATIVE_PATH


def run_hook(stdin_text: str, diary_path: Path, now: datetime) -> str:
    """Verarbeitet ein Hook-Ereignis und liefert die Ausgabe fuer Claude.

    Die Ausgabe auf ``stdout`` wird bei ``UserPromptSubmit`` als Kontext an
    Claude uebergeben und erinnert daran, den Eintrag zu vervollstaendigen.

    >>> import tempfile
    >>> now = datetime.fromisoformat("2026-12-04T10:00:00+01:00")
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     path = Path(tmp) / "diary.md"
    ...     out = run_hook('{"session_id": "s", "prompt": "Hi"}', path, now)
    >>> out.startswith("Prompt-Tagebuch: Dieser Prompt wurde als Prompt 001")
    True
    """
    event = json.loads(stdin_text)
    prompt = event.get("prompt", "")
    session = event.get("session_id", "unbekannt")
    number = record_prompt(diary_path, prompt, session, now)
    return (
        f"Prompt-Tagebuch: Dieser Prompt wurde als Prompt {number:03d} in "
        f"{DIARY_RELATIVE_PATH} erfasst. Ergaenze nach der Bearbeitung Kurztitel "
        "und Ergebnisabschnitte; den Originalprompt nicht veraendern."
    )


def main(argv: list[str]) -> int:
    """Einstiegspunkt fuer Hook- und Verifikationsmodus.

    >>> import tempfile
    >>> now = datetime.now().astimezone()
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     path = Path(tmp) / "diary.md"
    ...     _ = record_prompt(path, "Hi", "s", now)
    ...     os.environ["PROMPT_DIARY_PATH"] = str(path)
    ...     try:
    ...         code = main(["--verify"])
    ...     finally:
    ...         del os.environ["PROMPT_DIARY_PATH"]
    OK
    >>> code
    0
    """
    if "--verify" in argv:
        path = diary_path_from_env()
        errors = verify_diary(path.read_text(encoding="utf-8"))
        for error in errors:
            print(error, file=sys.stderr)
        print("OK" if not errors else f"{len(errors)} Fehler gefunden.")
        return 1 if errors else 0
    try:
        now = datetime.now().astimezone()
        print(run_hook(sys.stdin.read(), diary_path_from_env(), now))
    except Exception as exc:  # Hook darf den Prompt nie blockieren.
        print(f"prompt_diary-Hook fehlgeschlagen: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
