#!/usr/bin/env python3
"""Check the offline 0.15 discovery fixtures without launching an agent."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "cli"), str(ROOT)]

from benchmarks.runners.discovery import evaluate
from benchmarks.runners.harness import HarnessError, git_dirty, git_head
from memory_custodian import __version__


def method_digest() -> str:
    sources = [
        ROOT / "scripts/check-discovery.py",
        ROOT / "benchmarks/runners/discovery.py",
        ROOT / "benchmarks/runners/harness.py",
        *sorted((ROOT / "cli/memory_custodian").glob("*.py")),
    ]
    digest = hashlib.sha256()
    for path in sources:
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_text(encoding="utf-8").encode()).digest())
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--record", type=Path, help="Create a new offline evidence file.")
    output.add_argument("--verify", type=Path, help="Compare deterministic results only.")
    parser.add_argument("--timing-rounds", type=int, default=0, help="Optional warm-process timing repetitions.")
    args = parser.parse_args(argv)
    if args.timing_rounds < 0:
        parser.error("--timing-rounds must be nonnegative")
    try:
        results, timings = evaluate(ROOT, args.timing_rounds)
        if args.verify:
            reference = json.loads(args.verify.read_text(encoding="utf-8"))
            if reference["schema"] != 1 or reference["results"] != results:
                raise HarnessError("Discovery results differ from the specified record")
        if args.record:
            record = {
                "schema": 1, "evidence_class": "offline-fixture", "package": __version__,
                "git_commit": git_head(ROOT), "git_dirty": git_dirty(ROOT),
                "method_sha256": method_digest(), "python": platform.python_version(),
                "platform": platform.platform(), "results": results, "latency_ms": timings,
            }
            with args.record.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(record, handle, indent=2, sort_keys=True)
                handle.write("\n")
        pilot = results["pilot"]
        print(f"Strict reads: {len(pilot)} tasks, {sum(row['facts'] for row in pilot.values())} fact checks")
        for family, samples in timings.items():
            print(f"{family}: {results[family]['metrics']}")
            if samples:
                p95 = sorted(samples)[math.ceil(0.95 * len(samples)) - 1]
                print(f"  snapshot + scan p95: {p95:.3f} ms ({len(samples)} queries)")
        print("PASS: offline fixture checks only. No historical task was regraded.")
        return 0
    except (HarnessError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Discovery evaluation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
