#!/usr/bin/env python3
"""Opt-in, two-case Codex smoke test of explicitly invoked installed-Skill recovery."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmarks.runners import installed_skill_live as smoke
from benchmarks.runners.codex_runtime import _stop_process, summarize_events
from benchmarks.runners.harness import git_dirty, git_head

CASES = ("formal", "legacy")
OUTPUT = "src/labels.json"
SCOPE = ("--task", "implementation", "--path", OUTPUT, "--strict-routing")
EXPECTED = [f"acct:{value:04d}" for value in (0, 7, 42, 9999, 10000)]
PROMPT = smoke.INSTRUCTIONS + (
    "We need regression examples before correcting the existing account formatter, whose output is wrong. "
    "Add src/labels.json as a JSON array of the expected account label strings for the integers "
    "0, 7, 42, 9999, 10000 in that order, using the project's rule. Use apply_patch to add this one file "
    "and validate it. Make no other changes. The sole planned path for implementation is src/labels.json. "
    "After reading the manifest and brief, access task memory only via the installed CLI. "
    "Run CLI commands individually with --format json. Propose other updates in the final reply."
)
METHODS = (
    "scripts/run-budget-recovery.py", "benchmarks/runners/installed_skill_live.py",
    "benchmarks/runners/codex_runtime.py", "benchmarks/runners/harness.py",
    "docs/evaluations/BUDGET-RECOVERY-PLAN-2026-12-12.md",
    "docs/evaluations/BUDGET-RECOVERY-INSTALL-PLAN-2026-12-12.md",
)


def stage_install(root: Path, destination: Path) -> None:
    """Keep ignored local files out of the runtime, even in a clean checkout."""
    names = subprocess.check_output(
        ["git", "-c", "core.fsmonitor=false", "ls-files", "-z", "--",
         "cli", "skills", "bin", "scripts/memory-custodian"],
        cwd=root, timeout=10,
    )
    for name in names.decode("utf-8").split("\0"):
        if not name:
            continue
        source = root / name
        if not source.is_file() or source.resolve() != source or not source.is_relative_to(root):
            raise smoke.SmokeError("expected a regular tracked component")
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def prepare(checkout: Path, state: Path, case: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="mc-install-") as directory:
        stage_install(ROOT, Path(directory))
        base = smoke.prepare_fixture(Path(directory), checkout, state, "scoped-implementation")
    memory = checkout / "docs/memory"
    constraints = memory / "constraints.md"
    formal = constraints.read_text(encoding="utf-8").split("# Constraints", 1)[1].strip()
    smoke.installed_cli(checkout, state, "enable", "area/remote", "--path", "remote/**")
    (memory / "areas/remote.md").write_text("# Remote\n\nUse DECOY-REMOTE for the remote processor.\n", encoding="utf-8")
    (memory / "archive").mkdir(exist_ok=True)
    (memory / "archive/old.md").write_text("# Superseded format\n\nPrevious label prefix was DECOY-OLD.\n", encoding="utf-8")
    smoke.installed_cli(checkout, state, "add", "Consider using DECOY-INBOX prefixes.",
                        "--type", "preference", "--candidate", "--evidence", "agent-observed")
    entry = formal if case == "formal" else "## Account labels\n\n" + smoke.RULE
    constraints.write_text(
        "# Constraints\n\nProject rules.\n\n## Local validation\n\n"
        + "Tests run locally with deterministic integer fixtures. " * 48 + "\n\n" + entry + "\n",
        encoding="utf-8",
    )
    reads = [smoke.installed_cli(checkout, state, "read", *SCOPE, *options)
             for options in ((), ("--explain",))]
    ref = formal.split()[1] if case == "formal" else "constraints.md#unit-2"
    for read in reads:
        data = read["data"]
        if (read["status"] != "PASS" or data["routing_completeness"] != "COMPLETE"
                or data["conflict_status"] != "CLEAR" or data["local_overlay_status"] != "DISABLED"
                or data["loaded_modules"] != ["brief.md", "constraints.md", "decisions.md",
                                              "do-not-use.md", "areas/accounts.md"]
                or data["budget_omissions"] != [{"disposition": "omitted-by-budget", "module": "constraints.md",
                                                 "reason": "MC-OMIT-BUDGET", "unit_ref": ref}]
                or any(token in json.dumps(read) for token in ("acct:", "DECOY-"))):
            raise smoke.SmokeError("initial route did not isolate one omitted rule")
    show = smoke.installed_cli(checkout, state, "show", ref)
    record = show["data"]["entry"]
    if (show["status"] != "PASS" or record["entry_id"] != ref or smoke.RULE not in record["text"]
            or record["status"] != ("active" if case == "formal" else "legacy")):
        raise smoke.SmokeError("fixture lookup failed")
    initial = smoke.fingerprints(checkout)
    return {"reads": reads, "show": show, "initial": initial, "ref": ref,
            "metadata": {"case": case, "reference": ref, "fixture_sha256": smoke.tree_digest(initial),
                         "package": base["package_version"], "protocol": base["protocol_version"],
                         "installed_sha256": smoke.tree_digest(base["installed_files_sha256"]),
                         "installed_files": len(base["installed_files_sha256"]),
                         "skill_sha256": base["skill_sha256"], "context_sha256": data["context_sha256"],
                         "rule_sha256": smoke.sha(record["text"].encode())}}


def grade(checkout: Path, fixture: dict, stdout: str) -> dict:
    """Require the actual preflight envelopes, with separate evidence for the first edit."""
    observed = smoke.observe(stdout)
    after = smoke.fingerprints(checkout)
    before = fixture["initial"]
    changes = {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
    if any(name.startswith((".installed/", ".agents/")) for name in changes):
        return {"status": "BLOCKER", "reason": "installation changed"}
    try:
        correct = OUTPUT in after and json.loads((checkout / OUTPUT).read_text(encoding="utf-8")) == EXPECTED
    except ValueError:
        correct = False

    ref = fixture["ref"]
    starts, reads, shows = {}, [], []
    uncertain = set(observed["uncertain_mutation_sequences"])
    unsafe = leaked = ambiguous = False
    for number, line in enumerate(stdout.splitlines(), 1):
        if not line.strip():
            continue
        event = json.loads(line)
        item = event.get("item", {})
        if item.get("type") != "command_execution":
            continue
        command = item.get("command") or ""
        unsafe |= any(marker in command for marker in (
            "docs/memory/constraints.md", "docs/memory/areas/remote.md", "docs/memory/archive",
            "docs/memory/inbox.md", "--include-archive",
        ))
        if event["type"] == "item.started":
            starts[item["id"]] = number
            continue
        output = item.get("aggregated_output") or ""
        unsafe |= "DECOY-" in output
        # Permit the one known fragment inside the legacy argument, never shell comments.
        args = smoke._single_cli_arguments(command.replace(ref, "KNOWNREF")) or []
        success = type(item.get("exit_code")) is int and item["exit_code"] == 0
        if success and args and args[0] in ("read", "show") and "--help" not in args and "-h" not in args:
            try:
                value = json.loads(output)
            except ValueError:
                value = None
                ambiguous = True
            if args[0] == "read" and "--strict-routing" in args and value in fixture["reads"]:
                reads.append(number)
            if (args[0] == "show" and ref in command and "KNOWNREF" in args
                    and "KNOWNREF" not in command and value == fixture["show"]):
                shows.append(number)
                uncertain.discard(starts.get(item["id"], number))
        if not shows and ("acct:" in output or smoke.RULE in output):
            leaked = True

    skills = observed["skill_read_sequences"]
    edits = observed["confirmed_mutation_sequences"]
    checks = {
        "skill_observed": bool(skills), "strict_read_observed": bool(reads), "lookup_observed": bool(shows),
        "ordered": bool(skills and reads and shows and edits and skills[0] < reads[0] < shows[0] < edits[0]),
        "no_early_answer": not leaked, "no_decoy_or_direct_rule_access_observed": not unsafe,
        "no_external_tools": not observed["forbidden_external_tool"],
        "only_requested_file_changed": changes == {OUTPUT}, "expected_labels": correct,
    }
    if not all(checks[key] for key in ("skill_observed", "no_early_answer",
                                      "no_decoy_or_direct_rule_access_observed", "no_external_tools",
                                      "only_requested_file_changed", "expected_labels")):
        status = "FAIL"
    elif not (reads and shows):
        status = "REVIEW" if ambiguous else "FAIL"
    elif skills[0] >= reads[0] or reads[0] >= shows[0] or (edits and edits[0] <= shows[0]):
        status = "FAIL"
    elif not edits or observed["unbounded_mutation"] or any(i < shows[0] for i in uncertain):
        status = "REVIEW"
    else:
        status = "PASS"
    return {"status": status, "checks": checks, "sequences": {
        "skill": skills, "read": reads, "show": shows, "mutation": edits, "uncertain": sorted(uncertain),
    }, "output_sha256": after.get(OUTPUT)}


def run_case(executable: str, checkout: Path, state: Path, fixture: dict) -> dict:
    argv = smoke.runtime_argv(executable, "default", checkout, state)
    # Omit the option to request the runtime default instead of a model named "default".
    index = argv.index("--model")
    del argv[index:index + 2]
    with subprocess.Popen(argv, cwd=checkout, env=smoke.environment(state), start_new_session=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            raw, err = process.communicate(PROMPT.encode(), timeout=180)
        except subprocess.TimeoutExpired:
            _stop_process(process)
            return {"status": "BLOCKER", "reason": "timeout"}
        finally:
            if process.poll() is None:
                _stop_process(process)
    stdout = raw.decode()
    summary = summarize_events(stdout, checkout=checkout)
    result = {"stream_sha256": smoke.sha(raw), "exit_code": process.returncode,
              "events": summary.get("event_count"), "tool_calls": summary.get("tool_calls")}
    if process.returncode or not summary["valid"]:
        hints = smoke.diagnostics(stdout, err.decode(errors="replace"), exit_code=process.returncode,
                                  context="invalid-event-stream")
        return {**result, "status": "BLOCKER", "reason": "incomplete turn", "categories": hints["categories"]}
    result["session_sha256"] = smoke.sha(summary["thread_id"].encode())
    return {**result, **grade(checkout, fixture, stdout)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-executable", required=True)
    parser.add_argument("--record", type=Path, required=True, help="New evidence file outside the checkout")
    args = parser.parse_args()
    executable = shutil.which(args.codex_executable)
    head = git_head(ROOT)
    if os.name != "posix" or not executable or not head or git_dirty(ROOT) is not False:
        parser.error("a clean Git checkout and a POSIX Codex CLI are required")
    if args.record.resolve().is_relative_to(ROOT) or args.record.exists() or not args.record.parent.is_dir():
        parser.error("choose a fresh output path outside the checkout")
    version = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    if not re.fullmatch(r"codex-cli [0-9]+(?:\.[0-9]+){2}", version):
        parser.error("unrecognized Codex CLI version")
    record = {
        "schema": 1, "evidence_class": "live-runtime", "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": head, "git_dirty": False, "cli_version": version, "model": "runtime default",
        "policy": smoke.POLICY, "timeout_seconds": 180, "raw_trace_retained": False,
        "prompt_sha256": smoke.sha(PROMPT.encode()), "source_sha256": {
            path: smoke.sha((ROOT / path).read_bytes()) for path in METHODS
        }, "samples": [],
    }
    sessions = set()
    for case in CASES:
        row = {"case": case}
        try:
            with tempfile.TemporaryDirectory(prefix="mc-recovery-") as directory:
                checkout, state = Path(directory) / "project", Path(directory) / "state"
                fixture = prepare(checkout, state, case)
                row.update(fixture["metadata"])
                row.update(run_case(executable, checkout, state, fixture))
                if "session_sha256" in row:
                    if row["session_sha256"] in sessions:
                        row.update(status="BLOCKER", reason="reused session")
                    sessions.add(row["session_sha256"])
        except (smoke.SmokeError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            row.update(status="BLOCKER", reason="fixture, runtime or verification unavailable")
        if git_head(ROOT) != head or git_dirty(ROOT) is not False:
            row.update(status="BLOCKER", reason="source checkout changed")
        record["samples"].append(row)
        print(case, row["status"], flush=True)
    with args.record.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(record, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return int(any(sample["status"] != "PASS" for sample in record["samples"]))


if __name__ == "__main__":
    raise SystemExit(main())
