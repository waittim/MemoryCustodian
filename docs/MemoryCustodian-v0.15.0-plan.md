# MemoryCustodian 0.15.0 scope and validation

**Finalized for v0.15.0 release, 2026-12-28 (candidate prepared 2026-12-12).** The branch starts at `origin/main`
commit `c6cd5b1` (v0.14.0). Commits `a22ba9b` and `5bef150` implement the
package changes. Protocol 0.8 and Entry schema 3 remain in effect.
No migration is required.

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

## Independent review and follow-up

A read-only review of the first two branch commits found one more case.
A manifest could route `rules/sample.md` directly without registering it in
the optional index. Omitted bullets then advertised unusable `#unit-N`
references. A heading with the ID of a real preference could hide the
preference from `loaded_entry_ids` and send a reader to the wrong text.

Commit `5bef150` uses the snapshot's canonical flag to give those units
one-based source lines. Two new regression tests cover the direct route
and a declared area that still supports `show`. The reviewer verified both
reproductions against the fix and found no change to route selection,
selected content or lookup authority. The review also reproduced the 18
offline routes, 30 dependencies, 106 fact checks and both lexical fixtures.

The [installed Skill test](evaluations/BUDGET-RECOVERY-RESULTS-2026-12-12.md)
observed successful recovery before editing in both reference formats.
The first sample and the separate package-matched sample remain available.

## Initial local validation at `a22ba9b`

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

## Validation after review

The full macOS suite passed 626 tests on Python 3.12.16 at `2332d7c`.
After the fixture isolation change at `89613de`, all 21 recovery and
installed-Skill tests passed, including the new staging control. The
deterministic discovery results matched the original record.

The final package inputs match `5bef150`. On that clean commit, Python
3.13.14 built both formats twice. Repeated builds matched byte for byte.
Both formats agreed on all file bytes and modes and passed the extracted
wrapper checks described above.

| Format | Entries | SHA-256 |
| --- | ---: | --- |
| ZIP | 61 | `d1d43287866bcc6ec81d372e4676886c6e93729c4463202f05739e23539ce354` |
| tar.gz | 61 | `047aee2912ad7ee81aa6c15a86f3ee24b1c4aa8527f0794fb3ff547c959b1f36` |

CI runs offline discovery verification on Linux and Windows. Live
inference remains opt-in. Branch CI passed for `dc301b1` in
[run 49018210570](https://github.com/waittim/MemoryCustodian/actions/runs/49018210570).
Removing the development-candidate notice from `README.md` changes the plugin
payload, so the final `v0.15.0` release archives and `.sha256` files are
rebuilt from the release commit and attached to the GitHub Release; the
candidate checksums above remain tied to `5bef150`.
