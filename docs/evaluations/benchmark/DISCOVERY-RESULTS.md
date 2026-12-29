# Scoped discovery in the 0.15.0 candidate

**Decision, 2026-12-12.** Ship the budget reference correction for review.
Keep the direct lexical scan in the offline benchmark. Defer production
search, advisory recall and persistent indexing under the
[roadmap gate](../../MemoryCustodian-v0.13-to-v1.0-roadmap.md#611-release-gate).
The pinned tasks exposed no missing facts in a correctly scoped read.
The one controlled example of a useful extra match required deliberately
overfilling a file.

The [record](DISCOVERY-2026-12-12.json) comes from clean commit
`a22ba9baf233d34d752ebdb356d5a57626427572`. Its SHA-256 is
`ef9a5ea9d9f78710ef39bf2e8fdbfb50ddfd7de3aa09f0ef14650da701957e85`.

## Did a strict read deliver the declared facts?

All **18/18** development tasks received their **30/30** declared module
dependencies and **106/106** required fact occurrences. Counts include
repeated facts across tasks. Each read had complete routing, clear structural
conflict status and zero budget omissions. Two tasks deliberately include
conflicting prose and two include superseded prose. Delivering the labeled
text says nothing about whether a reader resolves those statements correctly.

The [runner](../../../benchmarks/runners/discovery.py) verifies the task tree
and pinned fixture hashes, recreates each isolated `MEMORYCUSTODIAN` checkout
with its original task overlay, then calls the production CLI entry point
in process. It uses every declared touched path, `--strict-routing`,
`--no-local` and `--format json`. Task categories supply explicit inputs.

| Original category | Canonical task |
| --- | --- |
| Architecture and planning, refactoring | `planning` |
| History and prior decisions | `history` |
| Implementation, bug fixing, stale or conflicting memory | `implementation` |

Each check requires the expected module set, complete dependency bodies in
the returned context, exact fact lines in those bodies, a matching context
digest and an unchanged checkout. No hidden grader or agent runs.

The [original live pilot](RESULTS.md) recorded four MemoryCustodian failures.
The new checks found both currency rules in `constraints.md`, the export
refactor requirement in `constraints.md`, and the archive and area rules in
`brief.md` for their respective tasks. Historical traces cannot establish
which facts an agent actually saw or used. All 72 original outcomes stand.

## What did the lexical scan find?

Eight [labeled queries](../../../benchmarks/discovery/queries.json) use a
separate fixture. It combines five NightNotes records with a timestamp
preference and the pinned Route Notes manifest. The expanded case adds
250 synthetic export preferences before the timestamp preference. These
sizes exercise small-project behavior and a controlled overflow. Neither
estimates a production workload.

| Measure | 6 eligible entries | 256 eligible entries |
| --- | ---: | ---: |
| Budget omissions from strict read | 0 | 245 |
| Relevant query-entry pairs present in strict read | 10/10 | 9/10 |
| Lexical Recall@5 | 87.5% | 75.0% |
| Lexical Recall@10 | 87.5% | 75.0% |
| Lexical Precision@5 | 22.5% | 20.0% |
| Hard constraint false positives at 10 | 0/19 | 0/19 |
| Superseded hits at 10 | 0/11 | 0/43 |
| Snapshot and scan p95 | 22.224 ms | 45.642 ms |

The scan found the timestamp preference even after it fell outside the
budget. The read also identified that entry by its formal ID for explicit
`show` inspection. Both scans missed the offline constraint for “airplane
mode connectivity”. On the expanded fixture, repeated export preferences
displaced the JSON decision for “JSON backup portability”.

The scan considers active entries in strictly selected shared modules,
including entries omitted for budget. It scores the count of distinct shared
case-folded alphanumeric terms in titles, typed bodies and reasons. It drops
zero scores, sorts by descending score then ascending Entry ID and keeps
ten. Four high-overlap controls cover a superseded entry, an inbox candidate,
an archived entry and an unselected area. None appeared in any result.
The raw selected file can still show superseded history. The command checks
the complete strict read and the checkout hash again after scanning.

Recall averages each query's relevant fraction retrieved at the given cutoff.
Precision divides relevant top-five hits by five per query, including empty
positions. Hard constraint false positives use all nonrelevant query–constraint
pairs as the denominator. Stale rates divide returned superseded IDs by all
returned hits. The eight labels are development examples. A larger independent
sample would be needed to estimate general retrieval quality.

## Reproduction

Run the deterministic comparison from the repository root.

```sh
python3 scripts/check-discovery.py --verify docs/evaluations/benchmark/DISCOVERY-2026-12-12.json
```

To measure a fresh sample, use a new file outside the working tree.

```sh
python3.13 scripts/check-discovery.py --timing-rounds 10 --record /tmp/mc-discovery-new.json
```

The reference machine was an Apple M4 with 16 GiB RAM running macOS 26.6.2
arm64 and CPython 3.13.14. Each size used 80 serial queries in a warm process,
ten rounds in file order. Each observation includes a fresh Markdown snapshot,
strict context construction and scoring. It excludes process startup,
fixture preparation and CLI output rendering. The p95 is the 76th sorted
observation. CI compares deterministic results only. The record includes
raw latencies, source and corpus digests, context hashes, ranked IDs and
missing labels. It retains no agent traces or user memory.

Reopen product recall when a representative task repeatedly misses needed
active memory with correct explicit scope and a lexical scan adds value
beyond the existing omission references. Consider an index only after
measuring a relevant scan cost and meeting the separate invalidation and
deletion gates.
