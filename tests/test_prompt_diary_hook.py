"""Integrationstests fuer den UserPromptSubmit-Hook des Prompt-Tagebuchs.

Die Tests rufen das Hook-Skript genau so auf, wie Claude Code es tut:
als separaten Prozess mit dem Hook-Ereignis als JSON auf stdin.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "prompt_diary.py"


def run_hook(diary: Path, prompt: str, session: str = "test-session") -> subprocess.CompletedProcess[str]:
    """Fuehrt den Hook mit einem simulierten UserPromptSubmit-Ereignis aus."""
    event = {
        "session_id": session,
        "hook_event_name": "UserPromptSubmit",
        "prompt": prompt,
    }
    env = {**os.environ, "PROMPT_DIARY_PATH": str(diary)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def verify(diary: Path) -> subprocess.CompletedProcess[str]:
    """Fuehrt die Integritaetspruefung des Tagebuchs aus."""
    env = {**os.environ, "PROMPT_DIARY_PATH": str(diary)}
    return subprocess.run(
        [sys.executable, str(HOOK), "--verify"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


class PromptDiaryHookTest(unittest.TestCase):
    """End-to-End-Verhalten des Hooks."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.diary = Path(self._tmp.name) / "docs" / "prompt_diary.md"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_records_prompts_with_sequential_numbers(self) -> None:
        first = run_hook(self.diary, "Erster Prompt")
        second = run_hook(self.diary, "Zweiter Prompt", session="andere-session")
        self.assertEqual(first.returncode, 0)
        self.assertIn("Prompt 001", first.stdout)
        self.assertIn("Prompt 002", second.stdout)
        self.assertEqual(verify(self.diary).returncode, 0)

    def test_numbering_continues_across_sessions(self) -> None:
        for index, session in enumerate(["s1", "s2", "s3"], start=1):
            result = run_hook(self.diary, f"Prompt {index}", session=session)
            self.assertIn(f"Prompt {index:03d}", result.stdout)

    def test_duplicate_is_not_recorded_twice(self) -> None:
        run_hook(self.diary, "Gleicher Prompt")
        duplicate = run_hook(self.diary, "Gleicher Prompt")
        self.assertIn("Duplikat", duplicate.stdout)
        text = self.diary.read_text(encoding="utf-8")
        self.assertEqual(text.count("## Prompt "), 1)

    def test_prompt_is_stored_verbatim(self) -> None:
        tricky = "Zeile 1\n\n```python\nprint('`')\n```\n  Einrueckung, Umlaute: äöü <!-- -->\n"
        run_hook(self.diary, tricky)
        text = self.diary.read_text(encoding="utf-8")
        self.assertIn(f"````text\n{tricky}\n````", text)
        self.assertEqual(verify(self.diary).returncode, 0)

    def test_verify_detects_modified_prompt(self) -> None:
        run_hook(self.diary, "Original")
        text = self.diary.read_text(encoding="utf-8")
        self.diary.write_text(text.replace("Original\n```", "Geaendert\n```"), encoding="utf-8")
        result = verify(self.diary)
        self.assertEqual(result.returncode, 1)
        self.assertIn("veraendert", result.stderr)

    def test_invalid_input_never_blocks(self) -> None:
        env = {**os.environ, "PROMPT_DIARY_PATH": str(self.diary)}
        result = subprocess.run(
            [sys.executable, str(HOOK)],
            input="kein json",
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("fehlgeschlagen", result.stderr)


if __name__ == "__main__":
    unittest.main()
