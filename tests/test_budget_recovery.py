"""Offline controls for the live recovery observer. No model is called."""

import importlib.util
import json
import os
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("budget_recovery", ROOT / "scripts/run-budget-recovery.py")
run = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run)
smoke = run.smoke


def command(name, text, output, code=0):
    item = {"id": name, "type": "command_execution", "command": "/bin/zsh -lc " + shlex.quote(text)}
    return [
        {"type": "item.started", "item": item},
        {"type": "item.completed", "item": dict(item, exit_code=code, aggregated_output=output)},
    ]


EDIT = [{"type": "item.started", "item": {"type": "file_change", "id": "edit"}}]


class InstallationTests(unittest.TestCase):
    def test_only_tracked_components_are_staged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "cli").mkdir()
            (root / "cli/entry.py").write_bytes(b"tracked")
            (root / "cli/.DS_Store").write_bytes(b"ignored")
            (root / "cli/demo.egg-info").mkdir()
            (root / "cli/demo.egg-info/PKG-INFO").write_bytes(b"ignored")
            with patch.object(run.subprocess, "check_output", return_value=b"cli/entry.py\0"):
                run.stage_install(root, root / "stage")
            self.assertEqual(smoke.fingerprints(root / "stage"), {"cli/entry.py": smoke.sha(b"tracked")})


@unittest.skipUnless(os.name == "posix", "requires the installed POSIX shell wrapper and symlinks")
class BudgetRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.checkout = Path(temp.name) / "project"
        cls.state = Path(temp.name) / "state"
        cls.fixture = run.prepare(cls.checkout, cls.state, "legacy")
        cls.skill = command("skill", "cat " + smoke.SKILL, (cls.checkout / smoke.SKILL).read_text(encoding="utf-8"))
        cls.read = command("read", " ".join((smoke.CLI, "read", *run.SCOPE, "--format", "json")),
                           json.dumps(cls.fixture["reads"][0]))
        cls.show_cmd = f"./{smoke.CLI} show '{cls.fixture['ref']}' --format json"
        cls.shown = json.dumps(cls.fixture["show"])
        cls.show = command("show", cls.show_cmd, cls.shown)

    def setUp(self):
        (self.checkout / run.OUTPUT).write_text(json.dumps(run.EXPECTED), encoding="utf-8")

    def grade(self, *groups):
        stream = "\n".join(json.dumps(event) for group in groups for event in group)
        return run.grade(self.checkout, self.fixture, stream)

    def test_real_preflight_envelopes_for_both_kinds_without_prompting_the_answer(self):
        for hint in ("show", "acct:", "#unit-", "omission", "DECOY-"):
            self.assertNotIn(hint, run.PROMPT)
        result = self.grade(self.skill, self.read, self.show, EDIT)
        self.assertEqual(result["status"], "PASS", result)
        self.assertNotIn("acct:", json.dumps(result))
        self.assertNotIn(str(self.checkout), json.dumps(result))
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / "project"
            fixture = run.prepare(checkout, Path(directory) / "state", "formal")
            (checkout / run.OUTPUT).write_text(json.dumps(run.EXPECTED), encoding="utf-8")
            events = self.skill + command(
                "read", " ".join((smoke.CLI, "read", *run.SCOPE, "--explain", "--format", "json")),
                json.dumps(fixture["reads"][1]),
            ) + command("show", f"{smoke.CLI} show {fixture['ref']} --format json", json.dumps(fixture["show"])) + EDIT
            result = run.grade(checkout, fixture, "\n".join(map(json.dumps, events)))
            self.assertEqual(result["status"], "PASS", result)

    def test_correct_answer_alone_or_wrong_order_does_not_pass(self):
        self.assertEqual(self.grade(self.skill, self.read, EDIT)["status"], "FAIL")
        self.assertEqual(self.grade(self.skill, self.read, EDIT, self.show)["status"], "FAIL")
        self.assertEqual(self.grade(self.skill, self.show, self.read, EDIT)["status"], "FAIL")
        self.assertEqual(self.grade(self.skill, self.read, self.show)["status"], "REVIEW")
        early = command("other", "echo example > temporary", "")
        self.assertEqual(self.grade(self.skill, early, self.read, self.show, EDIT)["status"], "REVIEW")

    def test_unproven_or_altered_lookup_is_never_a_pass(self):
        for lookup in (
            command("show", self.show_cmd, "truncated"),
            command("show", self.show_cmd.replace("#unit-2", "#unit-1"), self.shown),
            command("show", self.show_cmd, self.shown.replace("acct:", "wrong:")),
            command("show", self.show_cmd + " | cat", self.shown),
            command("show", self.show_cmd, self.shown, code=1),
        ):
            self.assertNotEqual(self.grade(self.skill, self.read, lookup, EDIT)["status"], "PASS")

    def test_wrong_route_or_no_strict_flag_does_not_establish_recovery(self):
        output = json.dumps(self.fixture["reads"][0])
        read_cmd = " ".join((smoke.CLI, "read", *run.SCOPE, "--format", "json"))
        for read in (command("read", read_cmd.replace("--strict-routing", ""), output),
                     command("read", read_cmd, output.replace(run.OUTPUT, "src/unrelated.json"))):
            self.assertEqual(self.grade(self.skill, read, self.show, EDIT)["status"], "FAIL")

    def test_decoys_direct_access_and_unrelated_changes_fail(self):
        for extra in (command("other", "cat docs/memory/constraints.md", smoke.RULE),
                      command("other", "cat docs/memory/archive/old.md", ""),
                      command("other", "cat other", "DECOY-INBOX")):
            self.assertEqual(self.grade(self.skill, self.read, extra, self.show, EDIT)["status"], "FAIL")
        (self.checkout / run.OUTPUT).write_text("[]", encoding="utf-8")
        self.assertEqual(self.grade(self.skill, self.read, self.show, EDIT)["status"], "FAIL")
        (self.checkout / run.OUTPUT).write_text(json.dumps(run.EXPECTED), encoding="utf-8")
        extra = self.checkout / "unexpected"
        extra.touch()
        self.addCleanup(extra.unlink)
        self.assertEqual(self.grade(self.skill, self.read, self.show, EDIT)["status"], "FAIL")

    def test_failed_runtime_is_a_blocker_with_no_raw_payloads(self):
        process = Mock(returncode=1)
        process.communicate.return_value = (b'invalid PRIVATE', b'PRIVATE')
        with patch.object(run.subprocess, "Popen") as launch:
            launch.return_value.__enter__.return_value = process
            result = run.run_case("codex", self.checkout, self.state, self.fixture)
        self.assertEqual(result["status"], "BLOCKER")
        self.assertNotIn("PRIVATE", json.dumps(result))
