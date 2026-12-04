# RobiEmu

Emulator für den Schulroboter **Robi** – Projektarbeit im OST-Modul
*AI-Assisted Programming*.

> **Status:** Projektsetup. Die Implementierung des Emulators hat noch nicht
> begonnen; Anforderungen und Architektur werden schrittweise (top-down)
> erarbeitet.

## Projektstruktur

```text
robiemu/
├── CLAUDE.md                    # Persistente Projektanweisungen für Claude Code
├── README.md
├── .claude/
│   ├── settings.json            # Hook-Konfiguration (UserPromptSubmit)
│   └── hooks/prompt_diary.py    # Automatische Erfassung der Prompts
├── docs/
│   └── prompt_diary.md          # Prompt-Tagebuch
└── tests/                       # Unit- und Integrationstests
```

## Voraussetzungen

- Python 3.12 oder neuer (bisher nur Standardbibliothek)

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## Tests ausführen

```bash
python3 -m doctest -v .claude/hooks/prompt_diary.py
python3 -m unittest discover -s tests -v
```

## Prompt-Tagebuch

Alle Prompts an Claude Code werden in
[`docs/prompt_diary.md`](docs/prompt_diary.md) vollständig, unverändert und
fortlaufend nummeriert dokumentiert. Die Erfassung erfolgt automatisch über
einen `UserPromptSubmit`-Hook. Die Integrität der Originalprompts lässt sich
jederzeit prüfen:

```bash
python3 .claude/hooks/prompt_diary.py --verify
```
