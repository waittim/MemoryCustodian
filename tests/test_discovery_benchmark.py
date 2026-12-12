"""Negative controls for the offline 0.15 discovery screen."""

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
import importlib.util
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.runners import discovery
from benchmarks.runners.harness import HarnessError, load_tasks, prepare_checkout
from memory_custodian.context_result import build_context_result


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("discovery_cli", ROOT / "scripts/check-discovery.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.checkout = Path(directory.name).resolve()
        self.labels = json.loads((ROOT / "benchmarks/discovery/queries.json").read_text(encoding="utf-8"))

    def test_pilot_checks_delivered_dependency_body_not_just_mentions(self):
        task = next(t for t in load_tasks(ROOT) if t["task_id"] == "field-ledger-currency")
        prepare_checkout(ROOT, task, "MEMORYCUSTODIAN", self.checkout)
        data = discovery.strict_read(self.checkout, "implementation", task["expected_touched_paths"])
        self.assertEqual(discovery.pilot_coverage(self.checkout, task, data)["facts"], 3)
        fact = task["required_constraints"][-1]
        misleading = fact + "\n" + data["rendered_context"].replace(fact, "")
        for override in (
            {"rendered_context": misleading},
            {"loaded_modules": ["brief.md"]},
            {"loaded_modules": data["loaded_modules"] + ["inbox.md"]},
            {"budget_omissions": [{"unit_ref": "constraints.md#unit-1"}]},
        ):
            with self.subTest(override=list(override)), self.assertRaises(HarnessError):
                discovery.pilot_coverage(self.checkout, task, {**data, **override})

    def test_pilot_rejects_incomplete_inputs_before_checkouts(self):
        with patch.object(discovery, "tree_hash", return_value="0" * 64), self.assertRaises(HarnessError):
            discovery.check_pilot(ROOT)
        with patch.object(discovery, "fixture_pin_issues", return_value=["drift"]), self.assertRaises(HarnessError):
            discovery.check_pilot(ROOT)

    def test_failed_strict_read_is_never_coverage(self):
        discovery.prepare_notes(ROOT, self.checkout, 0)
        (self.checkout / "docs/memory/constraints.md").unlink()
        with self.assertRaises(HarnessError):
            discovery.strict_read(self.checkout, "implementation", ["nightnotes/store.py"])

    def test_scan_excludes_lifecycle_and_unselected_modules_even_for_exact_matches(self):
        discovery.prepare_notes(ROOT, self.checkout, 0)
        context = build_context_result(
            self.checkout, self.checkout / "docs/memory", supplied_task="implementation",
            supplied_paths=["nightnotes/store.py"], strict_routing=True, no_local=True,
        )
        self.assertEqual(discovery.scan(context, "airplane mode connectivity"), [])
        self.assertEqual(discovery.scan(context, "TIMEZONE timezone"), [discovery.CURRENT])
        self.assertEqual(discovery.scan(context, "confirmed evidence"), [])
        # Explicit status and scope boundaries still apply to an in-memory snapshot.
        with self.assertRaises(HarnessError):
            discovery.scan(replace(context, strict_routing=False), "timezone")
        with self.assertRaises(HarnessError):
            discovery.scan(replace(context, return_code=2), "timezone")

    def test_check_detects_bad_labels_forbidden_hits_and_mutations(self):
        bad = {**self.labels, "queries": [{"query": "timezone", "relevant_entry_ids": [discovery.OLD]}]}
        with self.assertRaises(HarnessError):
            discovery.check_notes(ROOT, 0, bad)
        for invalid in self.labels["forbidden_entry_ids"]:
            with self.subTest(invalid=invalid), patch.object(discovery, "scan", return_value=[invalid]):
                with self.assertRaisesRegex(HarnessError, "Forbidden"):
                    discovery.check_notes(ROOT, 0, self.labels)

        def mutating_scan(context, query):
            (context.memory_dir / "unexpected.txt").write_text("side effect", encoding="utf-8")
            return []

        with patch.object(discovery, "scan", side_effect=mutating_scan), self.assertRaisesRegex(
            HarnessError, "changed during discovery"
        ):
            discovery.check_notes(ROOT, 0, self.labels)

    def test_metrics_penalize_short_lists_and_count_negative_pairs(self):
        rows = [
            {"relevant_entry_ids": ["A", "B"], "hits": ["A", "C", "old", "D", "E", "B"]},
            {"relevant_entry_ids": ["C"], "hits": []},
        ]
        scores = discovery.metrics(rows, {"A", "C"}, {"old"})
        self.assertEqual(scores["recall_at_5"], 0.25)
        self.assertEqual(scores["recall_at_10"], 0.5)
        self.assertEqual(scores["precision_at_5"], 0.1)
        self.assertEqual(scores["hard_constraint_fpr_at_10"], 0.5)
        self.assertEqual(scores["stale_rate_at_10"], 1 / 6)
        empty = discovery.metrics(rows[1:], {"C"}, set())
        self.assertIsNone(empty["hard_constraint_fpr_at_10"])
        self.assertIsNone(empty["stale_rate_at_10"])

    def test_evidence_is_exclusive_and_verification_detects_changed_results(self):
        path = self.checkout / "record.json"
        results = {"pilot": {}, "small": {"metrics": {}}}
        with patch.object(runner, "evaluate", return_value=(results, {"small": []})), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(runner.main(["--record", str(path)]), 0)
            record = path.read_bytes()
            self.assertNotIn(b"\r", record)
            self.assertEqual(runner.main(["--record", str(path)]), 1)
            self.assertEqual(path.read_bytes(), record)
            self.assertEqual(runner.main(["--verify", str(path)]), 0)
            results["small"]["metrics"]["recall_at_5"] = 1
            self.assertEqual(runner.main(["--verify", str(path)]), 1)
