"""Integrations- und Regressionstests fuer den UserPromptSubmit-Hook.

Die Tests rufen das Hook-Skript genau so auf, wie Claude Code es tut:
als separaten Prozess mit dem Hook-Ereignis als JSON auf stdin.

Regressionen aus dem Review (docs/review_findings.md):
F-08 (Plattformunabhaengigkeit), F-09 (keine Duplikaterkennung),
F-10 (Ueberschriften/Metadaten im Originalprompt).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "prompt_diary.py"
REAL_DIARY = ROOT / "docs" / "prompt_diary.md"


def _env(diary: Path, extra_path: Path | None = None) -> dict[str, str]:
    """Umgebung mit Tagebuchpfad und optional vorangestelltem PYTHONPATH."""
    env = {**os.environ, "PROMPT_DIARY_PATH": str(diary)}
    if extra_path is not None:
        env["PYTHONPATH"] = str(extra_path)
    return env


def run_hook(
    diary: Path, prompt: str, session: str = "test-session", extra_path: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Fuehrt den Hook mit einem simulierten UserPromptSubmit-Ereignis aus."""
    event = {"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": prompt}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=_env(diary, extra_path),
        check=False,
    )


def verify(diary: Path) -> subprocess.CompletedProcess[str]:
    """Fuehrt die Integritaetspruefung des Tagebuchs aus."""
    return subprocess.run(
        [sys.executable, str(HOOK), "--verify"],
        capture_output=True,
        text=True,
        env=_env(diary),
        check=False,
    )


class HookTestCase(unittest.TestCase):
    """Gemeinsames Setup: leeres Tagebuch in einem temporaeren Verzeichnis."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.diary = self.tmp / "docs" / "prompt_diary.md"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def headings(self) -> int:
        return self.diary.read_text(encoding="utf-8").count("\n## Prompt ")

    def assert_verify_ok(self) -> None:
        result = verify(self.diary)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "OK")


class BasicBehaviourTest(HookTestCase):
    """Grundverhalten des Hooks."""

    def test_records_prompts_with_sequential_numbers(self) -> None:
        first = run_hook(self.diary, "Erster Prompt")
        second = run_hook(self.diary, "Zweiter Prompt", session="andere-session")
        self.assertEqual(first.returncode, 0)
        self.assertIn("Prompt 001", first.stdout)
        self.assertIn("Prompt 002", second.stdout)
        self.assert_verify_ok()

    def test_numbering_continues_across_sessions(self) -> None:
        for index, session in enumerate(["s1", "s2", "s3"], start=1):
            result = run_hook(self.diary, f"Prompt {index}", session=session)
            self.assertIn(f"Prompt {index:03d}", result.stdout)

    def test_prompt_is_stored_verbatim(self) -> None:
        tricky = "Zeile 1\n\n```python\nprint('`')\n```\n  Einrueckung, Umlaute: äöü <!-- -->\n"
        run_hook(self.diary, tricky)
        text = self.diary.read_text(encoding="utf-8")
        self.assertIn(f"````text\n{tricky}\n````", text)
        self.assert_verify_ok()

    def test_verify_detects_modified_prompt(self) -> None:
        run_hook(self.diary, "Original")
        text = self.diary.read_text(encoding="utf-8")
        self.diary.write_text(text.replace("Original\n```", "Geaendert\n```"), encoding="utf-8")
        result = verify(self.diary)
        self.assertEqual(result.returncode, 1)
        self.assertIn("veraendert", result.stderr)

    def test_invalid_input_never_blocks(self) -> None:
        result = subprocess.run(
            [sys.executable, str(HOOK)],
            input="kein json",
            capture_output=True,
            text=True,
            env=_env(self.diary),
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("fehlgeschlagen", result.stderr)


class RepeatedPromptTest(HookTestCase):
    """F-09: Auch absichtlich wiederholte Prompts werden vollstaendig erfasst."""

    def test_identical_prompt_in_same_session_is_recorded_twice(self) -> None:
        first = run_hook(self.diary, "weiter")
        second = run_hook(self.diary, "weiter")
        self.assertIn("Prompt 001", first.stdout)
        self.assertIn("Prompt 002", second.stdout)
        self.assertEqual(self.headings(), 2)
        self.assert_verify_ok()


class PromptContentIsolationTest(HookTestCase):
    """F-10: Inhalte eines Originalprompts beeinflussen die Struktur nicht."""

    def test_ordinary_headings_in_prompt(self) -> None:
        run_hook(self.diary, "# Titel\n## Abschnitt\n### Unter")
        self.assertIn("Prompt 002", run_hook(self.diary, "zweiter").stdout)
        self.assert_verify_ok()

    def test_entry_heading_in_prompt_does_not_change_numbering(self) -> None:
        run_hook(self.diary, "Bitte so formatieren:\n## Prompt 042 – Beispiel")
        self.assertIn("Prompt 002", run_hook(self.diary, "zweiter").stdout)
        self.assert_verify_ok()

    def test_meta_comment_in_prompt_does_not_break_following_prompts(self) -> None:
        run_hook(self.diary, 'Auszug:\n<!-- prompt-meta: {"number": 9} -->')
        second = run_hook(self.diary, "zweiter")
        third = run_hook(self.diary, "dritter")
        self.assertEqual(second.stderr, "")
        self.assertIn("Prompt 002", second.stdout)
        self.assertIn("Prompt 003", third.stdout)
        self.assert_verify_ok()

    def test_fake_prompt_section_and_fences_in_prompt(self) -> None:
        fake = "### Originalprompt\n\n````text\nfalsch\n````\n~~~\n## Prompt 7\n"
        run_hook(self.diary, fake)
        self.assertIn("Prompt 002", run_hook(self.diary, "zweiter").stdout)
        self.assert_verify_ok()

    def test_code_block_in_result_section_is_ignored(self) -> None:
        run_hook(self.diary, "erster")
        with self.diary.open("a", encoding="utf-8") as handle:
            handle.write("\nErgebnis:\n\n```text\n## Prompt 099 – zitiert\n```\n")
        self.assertIn("Prompt 002", run_hook(self.diary, "zweiter").stdout)
        self.assert_verify_ok()


class VerifyRobustnessTest(HookTestCase):
    """Die Pruefung meldet Strukturfehler statt abzustuerzen."""

    def test_unclosed_code_block_is_reported(self) -> None:
        run_hook(self.diary, "erster")
        with self.diary.open("a", encoding="utf-8") as handle:
            handle.write("\n```\nvergessen zu schliessen\n")
        result = verify(self.diary)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Nicht geschlossener Codeblock", result.stderr)

    def test_malformed_meta_is_reported_without_traceback(self) -> None:
        run_hook(self.diary, "erster")
        text = self.diary.read_text(encoding="utf-8")
        start = text.index("<!-- prompt-meta: ")
        end = text.index(" -->", start) + len(" -->")
        self.diary.write_text(
            text[:start] + '<!-- prompt-meta: {"number": 1} -->' + text[end:], encoding="utf-8"
        )
        result = verify(self.diary)
        self.assertEqual(result.returncode, 1)
        self.assertIn("fehlendes Feld", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class PlatformTest(HookTestCase):
    """F-08: Lauffaehigkeit ohne fcntl (wie unter nativem Windows)."""

    def _fake_modules(self, with_msvcrt: bool) -> Path:
        fake = self.tmp / "fake_modules"
        fake.mkdir()
        (fake / "fcntl.py").write_text(
            'raise ModuleNotFoundError("No module named \'fcntl\'")\n', encoding="utf-8"
        )
        if with_msvcrt:
            log = self.tmp / "msvcrt.log"
            (fake / "msvcrt.py").write_text(
                "LK_LOCK, LK_UNLCK = 1, 0\n"
                "def locking(fd, mode, nbytes):\n"
                f"    with open({str(log)!r}, 'a') as f:\n"
                "        f.write(f'{mode} {nbytes}\\n')\n",
                encoding="utf-8",
            )
        return fake

    def test_windows_fallback_uses_msvcrt_lock(self) -> None:
        result = run_hook(self.diary, "unter Windows", extra_path=self._fake_modules(True))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Prompt 001", result.stdout)
        lock_calls = (self.tmp / "msvcrt.log").read_text(encoding="utf-8").split("\n")
        self.assertEqual(lock_calls[:2], ["1 1", "0 1"])
        self.assert_verify_ok()

    def test_missing_lock_modules_never_block(self) -> None:
        result = run_hook(self.diary, "ohne Sperrmodul", extra_path=self._fake_modules(False))
        self.assertEqual(result.returncode, 0)
        self.assertIn("fehlgeschlagen", result.stderr)


class RealDiaryTest(unittest.TestCase):
    """Das echte Prompt-Tagebuch ist konsistent und unveraendert."""

    @unittest.skipUnless(REAL_DIARY.exists(), "kein Tagebuch vorhanden")
    def test_real_diary_verifies(self) -> None:
        result = verify(REAL_DIARY)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
