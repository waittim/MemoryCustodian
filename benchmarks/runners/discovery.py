"""Offline discovery controls. Only the two fixed fixture families are inputs."""

from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
from time import perf_counter

from benchmarks.runners.harness import (
    HarnessError, fixture_pin_issues, isolation_issues, load_tasks, prepare_checkout, tree_hash,
)
from memory_custodian.context_result import ContextResult, build_context_result, context_sha256
from memory_custodian.entries import TYPED_BODY_FIELDS, render_active_entry, render_candidate_entry
from memory_custodian.main import main as cli
from memory_custodian.protocol import manifest_with_optional_module_index


# The v1 prompts, labels, declared dependencies and touched paths are immutable.
TASKS_SHA256 = "8d834529d1fafdd628940aa10e28bc24b19172b920ed8fbe9dff1aa862e7dc53"
TASKS = {
    "constraint-sensitive-implementation": "implementation",
    "bug-fixing": "implementation",
    "stale-or-conflicting-memory": "implementation",
    "architecture-planning": "planning",
    "refactoring": "planning",
    "history-prior-decision": "history",
}
DEMO_MODULES = ("brief.md", "subjects.md", "constraints.md", "decisions.md", "do-not-use.md")
OLD = "MC-PREF-20261212-00000001"
CURRENT = "MC-PREF-20261212-00000005"


def strict_read(checkout: Path, task: str, paths: list[str]) -> dict:
    args = ["read", "--project-root", str(checkout), "--task", task,
            "--strict-routing", "--no-local", "--format", "json"]
    for path in paths:
        args.extend(["--path", path])
    with redirect_stdout(StringIO()) as stream:
        code = cli(args)
    result = json.loads(stream.getvalue())
    data = result["data"]
    if (code or result["command"] != "read" or result["output_schema_version"] != 1
            or result["protocol_version"] != "0.8" or result["status"] != "PASS"
            or data["canonical_task"] != task or data["normalized_paths"] != sorted(paths)
            or data["routing_completeness"] != "COMPLETE" or data["conflict_status"] != "CLEAR"
            or data["local_overlay_status"] != "DISABLED"
            or context_sha256(data["rendered_context"]) != data["context_sha256"]):
        raise HarnessError("Strict read failed or returned an inconsistent context")
    return data


def pilot_coverage(checkout: Path, task: dict, data: dict) -> dict:
    """Check bytes in the delivered modules, not path mentions or grader labels."""
    task_id = task["task_id"]
    facts = task["required_constraints"]
    expected = {"brief.md", "constraints.md", "decisions.md"}
    if data["canonical_task"] != "history":
        expected.add("do-not-use.md")
    if (data["budget_omissions"] or facts != task["information_parity_check"]["facts"]
            or set(data["loaded_modules"]) != expected):
        raise HarnessError(f"{task_id}: unexpected scope, omissions or labels")
    lines = set()
    for path in task["memory_dependencies"]:
        module = Path(path).name
        body = (checkout / path).read_text(encoding="utf-8").strip()
        if module not in data["loaded_modules"] or f"\n## {module}\n\n{body}\n" not in data["rendered_context"]:
            raise HarnessError(f"{task_id}: missing routed dependency {module}")
        lines.update(body.splitlines())
    if not set(facts) <= lines:
        raise HarnessError(f"{task_id}: required facts absent from the declared dependencies")
    return {"context_sha256": data["context_sha256"], "facts": len(facts),
            "dependencies": len(task["memory_dependencies"])}


def check_pilot(root: Path) -> dict:
    if tree_hash(root / "benchmarks/tasks") != TASKS_SHA256:
        raise HarnessError("Development task definitions changed")
    tasks = load_tasks(root)
    issues = fixture_pin_issues(root, tasks)
    if issues:
        raise HarnessError("; ".join(issues))
    results = {}
    for task in tasks:
        with tempfile.TemporaryDirectory(prefix="mc-discovery-") as name:
            checkout = Path(name)
            prepare_checkout(root, task, "MEMORYCUSTODIAN", checkout)
            issues = isolation_issues(checkout, "MEMORYCUSTODIAN")
            if issues:
                raise HarnessError("; ".join(issues))
            before = tree_hash(checkout)
            data = strict_read(checkout, TASKS[task["category"]], task["expected_touched_paths"])
            results[task["task_id"]] = pilot_coverage(checkout, task, data)
            if tree_hash(checkout) != before:
                raise HarnessError(f"{task['task_id']}: checkout changed during read")
    return results


def prepare_notes(root: Path, checkout: Path, extra: int) -> None:
    """Extend a copy of the five NightNotes entries with synthetic controls."""
    source = root / "examples/nightnotes-video-demo/docs/memory"
    memory = checkout / "docs/memory"
    memory.mkdir(parents=True)
    # The pinned pilot manifest includes the optional preferences route.
    # Using it keeps the corpus independent of the installed package version.
    manifest = (root / "benchmarks/fixtures/route-notes/docs/memory/manifest.md").read_text(encoding="utf-8")
    manifest, _ = manifest_with_optional_module_index(manifest, "areas/remote.md")
    files = {name: (source / name).read_text(encoding="utf-8") for name in DEMO_MODULES}
    files["manifest.md"] = manifest
    bait = "JSON SQLite network session timestamp display timezone airplane mode connectivity"

    def preference(identifier, title, text, scope="project", **kwargs):
        return render_active_entry("preference", identifier, title, text, None, scope,
                                   ("user-confirmed",), **kwargs)

    old = preference(OLD, "Previous timezone", bait).replace(
        "Status: active", f"Status: superseded\nSuperseded-By: {CURRENT}",
    )
    current = preference(CURRENT, "Timestamp display", "Display timestamps in the local timezone.",
                         supersedes=OLD)
    # Put the same target last at both scales. Added preferences deliberately
    # exercise the context budget and share words with the queries.
    fillers = [
        preference(f"MC-PREF-20261212-{i + 100:08x}", f"Export layout {i}",
                   f"Use column {i} in the JSON backup of session files.")
        for i in range(extra)
    ]
    files["preferences.md"] = "\n\n".join(["# Preferences", old, *fillers, current])
    files["inbox.md"] = render_candidate_entry(
        "MC-INBOX-20261212-00000002", "Unconfirmed", "preference", bait,
        "project", ("agent-observed",), None,
    )
    files["archive/old.md"] = preference("MC-PREF-20261212-00000003", "Archived", bait)
    files["areas/remote.md"] = preference("MC-PREF-20261212-00000004", "Unselected", bait, "area:remote")
    for name, text in files.items():
        path = memory / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes((text.rstrip() + "\n").encode("utf-8"))


def terms(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", text.casefold()))


def scan(context: ContextResult, query: str) -> list[str]:
    """Direct scan of typed snapshot bodies. No index, saved state or routing changes."""
    if (not context.strict_routing or context.return_code or context.conflicts.status.value != "CLEAR"
            or context.completeness.value != "COMPLETE" or context.overlay.status.value != "DISABLED"):
        raise HarnessError("Scan requires an approved fixture route")
    requested = terms(query)
    modules = {m.module_id for m in context.routing.modules if m.loaded}
    hits = []
    for entry in context.snapshot.entries:
        if entry.status != "active" or entry.path.relative_to(context.memory_dir).as_posix() not in modules:
            continue
        body = " ".join(value for key, value in entry.field_bodies.items()
                        if key in TYPED_BODY_FIELDS or key == "Reason")
        score = len(requested & terms(entry.title + " " + body))
        if score:
            hits.append((-score, entry.entry_id))
    return [entry_id for _, entry_id in sorted(hits)[:10]]


def metrics(rows: list[dict], constraints: set[str], stale: set[str]) -> dict:
    r5 = r10 = relevant_at_five = false_hits = negatives = stale_hits = hits = 0
    for row in rows:
        relevant = set(row["relevant_entry_ids"])
        top = set(row["hits"][:10])
        five = set(row["hits"][:5])
        correct = len(five & relevant)
        relevant_at_five += correct
        r5 += correct / len(relevant)
        r10 += len(top & relevant) / len(relevant)
        negatives += len(constraints - relevant)
        false_hits += len(top & (constraints - relevant))
        stale_hits += len(top & stale)
        hits += len(top)
    return {
        "recall_at_5": r5 / len(rows), "recall_at_10": r10 / len(rows),
        "precision_at_5": relevant_at_five / (5 * len(rows)),
        "hard_constraint_false_positives": false_hits, "hard_constraint_negatives": negatives,
        "hard_constraint_fpr_at_10": false_hits / negatives if negatives else None,
        "stale_hits": stale_hits, "hits": hits,
        "stale_rate_at_10": stale_hits / hits if hits else None,
    }


def check_notes(root: Path, extra: int, labels: dict, timing_rounds: int = 0) -> tuple[dict, list[float]]:
    with tempfile.TemporaryDirectory(prefix="mc-notes-") as name:
        checkout = Path(name).resolve()
        prepare_notes(root, checkout, extra)
        original = tree_hash(checkout)
        paths = ["nightnotes/store.py"]
        before = strict_read(checkout, "implementation", paths)

        def capture():
            return build_context_result(
                checkout, checkout / "docs/memory", supplied_task="implementation",
                supplied_paths=paths, strict_routing=True, no_local=True,
            )

        context = capture()
        snapshot = context.snapshot
        if snapshot.entry_issues or snapshot.relation_issues or snapshot.subject_issues:
            raise HarnessError("Invalid structured fixture")
        forbidden = set(labels["forbidden_entry_ids"])
        known = {entry.entry_id for entry in snapshot.relation_entries}
        eligible = known - forbidden
        loaded = set(before["loaded_entry_ids"])
        omitted = set(before["omitted_entry_ids"])
        if (len(known) != 10 + extra or len(forbidden) != 4 or not forbidden <= known
                or loaded & forbidden != {OLD} or eligible != (loaded - {OLD}) | omitted
                or loaded & omitted or (CURRENT in omitted) != bool(extra)):
            raise HarnessError("Unexpected eligibility, budget or exclusion controls")
        constraints = {e.entry_id for e in snapshot.entries if "Constraint" in e.field_bodies} & eligible
        stale = {e.entry_id for e in snapshot.entries if e.status == "superseded"}
        rows = []
        for case in labels["queries"]:
            query = case["query"]
            relevant = set(case["relevant_entry_ids"])
            if (not terms(query) or not relevant or len(case["relevant_entry_ids"]) != len(relevant)
                    or not relevant <= eligible):
                raise HarnessError("Query or relevance labels invalid")
            hits = scan(context, query)
            if not set(hits) <= eligible or len(hits) != len(set(hits)):
                raise HarnessError("Forbidden, unknown or duplicate result")
            rows.append({**case, "hits": hits, "absent_from_read": sorted(relevant - loaded)})

        # Rebuild the strict shared snapshot on every timed query. All timing
        # is descriptive and separate from the deterministic CI comparison.
        elapsed = []
        for _ in range(timing_rounds):
            for row in rows:
                start = perf_counter()
                result = scan(capture(), row["query"])
                elapsed.append(round((perf_counter() - start) * 1000, 4))
                if result != row["hits"]:
                    raise HarnessError("Ranking changed on a fresh scan")
        if strict_read(checkout, "implementation", paths) != before or original != tree_hash(checkout):
            raise HarnessError("Fixture or authoritative read changed during discovery evaluation")
        return {
            "eligible_entries": len(eligible), "budget_omissions": len(omitted),
            "context_sha256": before["context_sha256"], "corpus_sha256": original,
            "metrics": metrics(rows, constraints, stale), "queries": rows,
        }, elapsed


def evaluate(root: Path, timing_rounds: int = 0) -> tuple[dict, dict]:
    pilot = check_pilot(root)
    labels_path = root / "benchmarks/discovery/queries.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    if (labels["schema"] != 1 or len(labels["queries"]) != 8
            or len({row["query"] for row in labels["queries"]}) != 8):
        raise HarnessError("Expected the eight v1 discovery queries")
    results = {"pilot": pilot, "task_tree_sha256": TASKS_SHA256,
               "labels_sha256": hashlib.sha256(labels_path.read_bytes()).hexdigest()}
    timings = {}
    for family, extra in (("small", 0), ("expanded", 250)):
        results[family], timings[family] = check_notes(root, extra, labels, timing_rounds)
    return results, timings
