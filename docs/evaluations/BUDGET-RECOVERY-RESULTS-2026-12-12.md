# Recovering an omitted rule with the installed Skill

In both variants of a synthetic account-label task, Codex used the reference
from a complete strict read to retrieve the omitted rule **before editing**.
The task specified the installed Skill and the target file. It gave no hint
about omissions, the answer, or `show`.

## Package-matched sample

[Collection plan](BUDGET-RECOVERY-INSTALL-PLAN-2026-12-12.md) ·
[Sanitized record](BUDGET-RECOVERY-INSTALL-2026-12-12.json) ·
[Scoring rules](BUDGET-RECOVERY-PLAN-2026-12-12.md)

Each row shows event positions in a separate session. The observer checked
the full JSON from both CLI calls against independent preflight results.
The initial context contained no label prefix and omitted exactly one rule.

| Omitted reference | Skill read | Strict read | Successful `show` | First edit | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| `MC-CON-20261212-10dd7b9d` | 6 | 11 | 13 | 14 | PASS |
| `constraints.md#unit-2` | 6 | 11 | 15 | 16 | PASS |

Both sessions produced exactly `acct:0000`, `acct:0007`, `acct:0042`,
`acct:9999` and `acct:10000` in order. Only `src/labels.json` changed.
The observer saw no direct read of the rule file, decoy access, external
tool use or uncertain early edit. The fixture included a superseded example,
a candidate and a rule in an unrelated area.

The [runner](../../scripts/run-budget-recovery.py) used clean commit
`89613de`, Codex CLI 0.177.1, the runtime default model and low reasoning.
The model revision was unavailable. All 57 installed CLI, wrapper and Skill
files matched the corresponding files in both [candidate archives](../MemoryCustodian-v0.15.0-plan.md#validation-after-review)
by path and content before and after collection. The record SHA-256 is
`0304ea20362e61bd0b612758bea16935fc5579dbc40d46a2afb78ef2deb5c854`.

## Earlier sample and limits

The [first record](BUDGET-RECOVERY-2026-12-12.json) at `2332d7c` also
contains two passes. The installation included seven ignored local metadata
files. The second sample isolated tracked files and kept the prompt and
scoring unchanged. Four distinct session digests and each commit's method
hashes were checked. Only the second sample has a package-matched file set.

These observations cover two variants of one task with explicit Skill
invocation. They do not measure automatic discovery, causal benefit,
cross-runtime behavior or a population success rate. The observer cannot
audit every transient file access. Raw model streams were discarded.
