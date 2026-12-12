"""A budget omission must identify the same source as explicit inspection."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from memory_custodian.entries import render_active_entry
from memory_custodian.index import build_index
from memory_custodian.main import main
from memory_custodian.snapshot import build_snapshot


SCOPE = ("--task", "implementation", "--path", "src/store.py", "--strict-routing", "--no-local")


class BudgetReferenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.memory = self.root / "docs/memory"
        self.cli("init")
        self.constraints = self.memory / "constraints.md"

    def cli(self, *args, expected=0):
        out = StringIO()
        with redirect_stdout(out):
            code = main([*args, "--project-root", str(self.root), "--format", "json"])
        result = json.loads(out.getvalue())
        if expected is not None:
            self.assertEqual(code, expected, result)
        return result["data"]

    def test_preamble_does_not_shift_legacy_lookups_or_audit(self):
        text = "# Constraints\n\nNewest first.\n\n- " + "hold " * 390 + (
            "\n- The second item exceeds the remaining space in this context pack.\n"
            "## Third item\nKeep this separate.\n"
        )
        self.constraints.write_text(text, encoding="utf-8")
        data = self.cli("read", *SCOPE)
        expected = ["constraints.md#unit-2", "constraints.md#unit-3"]
        self.assertEqual(data["omitted_entry_ids"], expected)
        self.assertNotIn("second item", data["rendered_context"])
        self.assertNotIn("Third item", data["rendered_context"])
        for ref, phrase in zip(expected, ("second item", "Third item")):
            self.assertIn(phrase, self.cli("show", ref)["entry"]["text"])
        # The fixture deliberately exceeds its budget. Compare the invocation
        # independently of the audit findings about the project's health.
        audit = self.cli("audit", "--routing-input", *SCOPE, expected=None)["invocation"]
        self.assertEqual(audit["budget_omissions"], expected)
        self.assertEqual(audit["context_sha256"], data["context_sha256"])
        self.assertEqual(self.cli("read", *SCOPE), data)
        self.assertEqual(self.constraints.read_text(encoding="utf-8"), text)

    def test_id_mentioned_by_bullet_cannot_hide_a_loaded_entry(self):
        entry_id = "MC-PREF-20261212-11111111"
        preference = render_active_entry(
            "preference", entry_id, "Keep examples small", "One example.", None,
            "project", ("user-confirmed",),
        )
        (self.memory / "preferences.md").write_text("# Preferences\n\n" + preference, encoding="utf-8")
        self.constraints.write_text(
            "# Constraints\n\n- " + "hold " * 420 + f"\n- See {entry_id} for details.\n",
            encoding="utf-8",
        )
        data = self.cli("read", *SCOPE)
        self.assertEqual(data["loaded_entry_ids"], [entry_id])
        self.assertEqual(data["omitted_entry_ids"], ["constraints.md#unit-2"])
        self.assertEqual(self.cli("show", "constraints.md#unit-2")["entry"]["text"],
                         f"- See {entry_id} for details.")

    def test_formal_h2_consumes_an_ordinal_but_keeps_its_own_id(self):
        entry_id = "MC-PREF-20261212-22222222"
        formal = render_active_entry(
            "preference", entry_id, "Examples", "Use examples.", None, "project", ("user-confirmed",),
        )
        (self.memory / "preferences.md").write_text(
            "# Preferences\n\nIntroduction.\n\n## First\n" + "hold " * 310
            + "\n\n" + formal + "\n\n## Third\nLegacy text.\n", encoding="utf-8",
        )
        data = self.cli("read", *SCOPE)
        self.assertEqual(data["loaded_entry_ids"], [])
        self.assertEqual([item["unit_ref"] for item in data["budget_omissions"]],
                         [entry_id, "preferences.md#unit-3"])
        self.assertEqual(self.cli("show", entry_id)["entry"]["status"], "active")
        self.assertIn("Legacy text.", self.cli("show", "preferences.md#unit-3")["entry"]["text"])

    def test_unindexed_prose_and_brief_use_source_lines_without_stealing_ordinals(self):
        self.constraints.write_text(
            "# Constraints\n\n- " + "hold " * 420 + "\nProse outside a bullet.\n- Another item.\n",
            encoding="utf-8",
        )
        (self.memory / "brief.md").write_text(
            "# Brief\n\n- " + "hold " * 520 + "\n- More context.\n", encoding="utf-8",
        )
        data = self.cli("read", *SCOPE)
        self.assertEqual([item["unit_ref"] for item in data["budget_omissions"]],
                         ["brief.md#line-4", "constraints.md#line-4", "constraints.md#unit-2"])
        self.assertEqual(self.cli("show", "constraints.md#unit-2")["entry"]["text"], "- Another item.")
        self.cli("show", "constraints.md#line-4", expected=1)

    def test_direct_route_outside_the_index_cannot_alias_an_active_id(self):
        entry_id = "MC-PREF-20261212-12345678"
        preference = render_active_entry(
            "preference", entry_id, "Examples", "Keep examples small.", None, "project", ("user-confirmed",),
        )
        (self.memory / "preferences.md").write_text("# Preferences\n\n" + preference, encoding="utf-8")
        manifest = self.memory / "manifest.md"
        manifest.write_text(manifest.read_text(encoding="utf-8").replace(
            "## Always load\n", "## Always load\n- rules/sample.md\n",
        ), encoding="utf-8")
        rule = self.memory / "rules/sample.md"
        rule.parent.mkdir(exist_ok=True)
        rule.write_text(
            "# Sample\n- " + "hold " * 700 + "\n- Omitted content.\n"
            + f"## {entry_id} — Cross-reference\nExplanation only.\n", encoding="utf-8",
        )
        data = self.cli("read", *SCOPE)
        self.assertEqual(data["routing_completeness"], "COMPLETE")
        self.assertEqual(data["conflict_status"], "CLEAR")
        self.assertIn("rules/sample.md", data["loaded_modules"])
        self.assertIn("Keep examples small.", data["rendered_context"])
        expected = ["rules/sample.md#line-3", "rules/sample.md#line-4"]
        self.assertEqual(data["omitted_entry_ids"], expected)
        self.assertEqual(data["loaded_entry_ids"], [entry_id])
        self.assertIn("Keep examples small.", self.cli("show", entry_id)["entry"]["text"])
        self.cli("show", "rules/sample.md#unit-2", expected=1)
        audit = self.cli("audit", "--routing-input", *SCOPE, expected=None)["invocation"]
        self.assertEqual(audit["budget_omissions"], expected)
        self.assertEqual(audit["context_sha256"], data["context_sha256"])

    def test_declared_area_retains_selectable_omissions(self):
        self.cli("enable", "area/store", "--path", "src/**")
        (self.memory / "areas/store.md").write_text(
            "# Store\n- " + "hold " * 700 + "\n- Retrieve this item.\n", encoding="utf-8",
        )
        ref = "areas/store.md#unit-2"
        self.assertEqual(self.cli("read", *SCOPE)["omitted_entry_ids"], [ref])
        self.assertEqual(self.cli("show", ref)["entry"]["text"], "- Retrieve this item.")

    def test_fenced_heading_is_not_an_id_and_does_not_suppress_legacy_lookup(self):
        self.constraints.write_text(
            "# Constraints\n\n- " + "hold " * 420
            + "\n## Example\n~~~md\n## MC-CON-20261212-abcdabcd — Example only\n~~~\n",
            encoding="utf-8",
        )
        self.assertEqual(self.cli("read", *SCOPE)["omitted_entry_ids"], ["constraints.md#unit-2"])
        listed = self.cli("list", "--status", "legacy")["entries"]
        self.assertIn("constraints.md#unit-2", [item["entry_id"] for item in listed])
        self.assertIn("Example only", self.cli("show", "constraints.md#unit-2")["entry"]["text"])
        self.cli("show", "MC-CON-20261212-abcdabcd", expected=1)

    def test_lookup_uses_captured_document_and_still_rejects_malformed_markdown(self):
        self.constraints.write_text("# Constraints\n- Original.\n", encoding="utf-8")
        snapshot = build_snapshot(self.memory, self.root)
        self.constraints.write_text("# Constraints\n- Replacement.\n~~~\n", encoding="utf-8")
        with patch("memory_custodian.index.build_snapshot", return_value=snapshot):
            records = build_index(self.root, self.memory)
        self.assertEqual([r.text for r in records if r.source == "constraints.md"], ["- Original."])
        self.cli("list", expected=1)
