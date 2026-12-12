# MemoryCustodian 0.15.0 scope and validation

**Local candidate, 2026-12-12.** The branch starts at `origin/main` commit
`c6cd5b1` (v0.14.0). Commit `a22ba9b` implements the candidate for package
0.15.0, Protocol 0.8 and Entry schema 3. No migration is required.

## Scope decision

The [roadmap](MemoryCustodian-v0.13-to-v1.0-roadmap.md#6-v0150--advisory-recall-and-rebuildable-derived-index)
makes product retrieval conditional on observed discovery failures.
The [offline evaluation](evaluations/benchmark/DISCOVERY-RESULTS.md) covers
work packages 15A, 15B and 15H. The declared facts reached all 18 strict
reads. A lexical scan recovered one deliberately omitted preference in
an expanded fixture and also missed relevant entries. Keep 15C–G deferred.
The package adds no search command, derived store, implicit route or new
authority schema.

## Reproduced CLI defect

With a preamble and three legacy items in `constraints.md`, make the first
item large enough to leave the last two outside the context budget. On the
base commit, `read` reported `#unit-3` and `#unit-4` for the omitted items.
`show` returned the third item for the first reference and failed to find
the second. A bullet quoting another entry's ID could also suppress that
entry from `loaded_entry_ids` even when its body was present.

The [regression tests](../tests/test_budget_references.py) now require
`#unit-2` and `#unit-3` to resolve to their respective texts. They also
cover quoted IDs, mixed formal and legacy headings, unindexed prose,
fenced examples, capture consistency, malformed Markdown and invocation
audit agreement. All six reproduced failures on the original code.
The [reference contract](../skills/memory-custodian/references/routing-policy.md#budget-references)
keeps entry selection and budget limits intact. Affected contexts can have
new hashes because the reported references are part of the rendered bytes.

## Local validation

| Check | Result |
| --- | --- |
| Full unittest suite on macOS with Python 3.12.16 | 618 passed, including 13 new tests |
| Skill and adapter checks | 50 scenarios, 17 Skill contracts, four adapter labels passed offline |
| Frozen benchmark and evidence checks | 18 tasks, 72 original records and current method hashes verified |
| Independent v2 contracts | 89/89 controls matched |
| Candidate checks | Version agreement, erasure wording, memory privacy and security, full audit and transaction audit passed |
| Discovery checks | Python 3.13.14 recorded results reproduced on Python 3.12.16 |

From the clean implementation commit, Python 3.13.14 built each plugin
format twice with `scripts/package-codex-plugin.py` and separate output
paths. Both builds of each format matched byte for byte.

| Format | Entries | SHA-256 |
| --- | ---: | --- |
| ZIP | 61 | `f4715ed3444508434e371594681c111e9eacb518f417910f691f2a6211463e30` |
| tar.gz | 61 | `962349f8d3ff12245a25045b55b82ee0af15d0bcbfcb34dc9cf155dfb2fd9665` |

The archives agreed on all file bytes and permission modes. In isolated
temporary projects, each extracted wrapper reported 0.15.0 and passed
initialization, strict read, routing, privacy, security and selected audit
checks. A subsequent overflow fixture verified both `show` targets and
unchanged repeat reads. The benchmark stays outside the plugin payload.

This evidence covers local code and package behavior. The CI workflow
also runs deterministic discovery verification on Linux and Windows.
Live-agent effectiveness, remote job outcomes and publication are outside
this local record.
