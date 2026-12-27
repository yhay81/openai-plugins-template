"""Exercise optional examples without installing a plugin or trusting a hook."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "plugins/scripted-skill/skills/summarize-issues"
HOOKS = ROOT / "examples/hooks"


@unittest.skipUnless(ISSUES.is_dir(), "Issue Summary example removed")
class IssueSummaryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.csv = self.directory / "test issues.csv"

    def summarize(self, path, expected_code=0):
        original = path.read_bytes() if path.exists() else None
        result = subprocess.run(
            [sys.executable, "-I", ISSUES / "scripts/summarize.py", "--", path],
            cwd=self.directory,
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, expected_code, result.stderr)
        if original is not None:
            self.assertEqual(path.read_bytes(), original)
        if expected_code:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_sample_counts_are_deterministic(self):
        sample = ISSUES / "assets/issues.csv"
        expected = (
            "| Status | High | Normal | Low | Total |\n"
            "| --- | ---: | ---: | ---: | ---: |\n"
            "| Open | 1 | 0 | 1 | 2 |\n"
            "| Blocked | 1 | 0 | 0 | 1 |\n"
            "| Done | 0 | 2 | 0 | 2 |\n"
            "| Total | 2 | 2 | 1 | 5 |\n"
        )
        self.assertEqual(self.summarize(sample), expected)
        header, *rows = sample.read_text(encoding="utf-8").splitlines()
        self.csv.write_text("\n".join([header, *reversed(rows)]), encoding="utf-8")
        self.assertEqual(self.summarize(self.csv), expected)

    def test_quoted_fields_bom_column_order_and_whitespace(self):
        self.csv.write_bytes(b'\xef\xbb\xbfPriority, ID ,status\r\n\r\n Low ,"X,2",BLOCKED\r\n')
        output = self.summarize(self.csv)
        self.assertIn("| Blocked | 0 | 0 | 1 | 1 |", output)
        self.assertNotIn("X,2", output)

    def test_bad_inputs_do_not_emit_partial_results_or_echo_ids(self):
        header = b"id,status,priority\n"
        row = b"DEMO-01,open,high\n"
        for data, message in (
            (b"", "columns"),
            (b"id,status,status\n", "columns"),
            (header, "at least one"),
            (header + row + row, "Line 3 repeats"),
            (header + b",done,high", "issue ID"),
            (header + b"DEMO-01,done", "three fields"),
            (header + b"DEMO-01,later,low", "status"),
            (header + b"DEMO-01,blocked,urgent", "priority"),
            (header + b'ID,"open,low', "unexpected end"),
            (header + b"\xff", "UTF-8"),
        ):
            with self.subTest(data=data):
                self.csv.write_bytes(data)
                error = self.summarize(self.csv, expected_code=2)
                self.assertIn(message, error)
                self.assertNotIn("DEMO-01", error)

    def test_missing_file(self):
        self.assertIn("Cannot read", self.summarize(self.csv, expected_code=2))


@unittest.skipUnless(HOOKS.is_dir(), "SessionStart example removed")
class HookExampleTest(unittest.TestCase):
    def test_startup_hook_ignores_event_content(self):
        config = json.loads((HOOKS / "hooks.json").read_bytes())
        [group] = config["hooks"]["SessionStart"]
        self.assertRegex("startup", group["matcher"])
        self.assertNotRegex("resume", group["matcher"])
        [handler] = group["hooks"]
        self.assertEqual(handler["type"], "command")
        self.assertEqual(handler["command"], 'python3 -I "${PLUGIN_ROOT}/hooks/session_start.py"')
        # Run the reviewed script directly, never evaluate the configuration as shell code.
        result = subprocess.run(
            [sys.executable, "-I", HOOKS / "session_start.py"],
            input='{"source":"startup","session_id":"example-session"}',
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertNotIn("example-session", result.stdout + result.stderr)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertIn("proposed dates", output["additionalContext"])


@unittest.skipUnless((ROOT / "plugins/advanced-plugin").is_dir(), "Project Brief example removed")
class OnboardingTest(unittest.TestCase):
    def test_setup_and_brief_links_resolve_inside_the_package(self):
        folder = ROOT / "plugins/advanced-plugin"
        manifest = json.loads((folder / "plugin.json").read_bytes())
        onboarding = manifest["extensions"]["com.openai"]["onboardingSkill"]
        setup = folder / onboarding
        self.assertEqual(setup, folder / "skills/setup/SKILL.md")
        for skill in (setup, folder / "skills/project-brief/SKILL.md"):
            links = re.findall(r"\]\(([^)]+)\)", skill.read_text(encoding="utf-8"))
            self.assertTrue(links)
            for link in links:
                target = (skill.parent / link).resolve()
                self.assertTrue(target.is_relative_to(folder))
                self.assertTrue(target.is_file(), target)


class StarterPackagesTest(unittest.TestCase):
    def test_each_remaining_starter_passes_the_cli(self):
        # New drafts in a derived repository must not block releases of unrelated packages.
        examples = (
            "meeting-notes",
            "basic-skill",
            "multi-skill",
            "scripted-skill",
            "advanced-plugin",
            "mcp-plugin",
            "app-integration",
        )
        present = [name for name in examples if (ROOT / "plugins" / name).exists()]
        if not present:
            self.skipTest("All starter packages removed")
        result = subprocess.run(
            [sys.executable, ROOT / "tools/marketplace.py", "check", *present],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in present:
            self.assertIn(f"OK  {name}@", result.stdout)
