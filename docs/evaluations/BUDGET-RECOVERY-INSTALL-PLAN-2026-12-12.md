# Budget recovery with a tracked installation

The [first sample](BUDGET-RECOVERY-2026-12-12.json) from clean commit
`2332d7c` passed both cases. Its SHA-256 is
`4dbce5c405e9e8cf9c45ad1de321fb28866f53a08a772510c4000730f30b3ac1`.
Retain the outcomes and method unchanged at that commit.

The original fixture recursively copied the CLI and Skill source trees.
Comparing the two installation digests to the plugin archive identified
seven extra files despite a clean Git status. Both copies contained the 57
matching wrapper, CLI and Skill files plus two Finder metadata files and
five generated Python packaging files. These extra files are machine-specific
and do not belong in an evaluation fixture.

For a separate sample, stage only tracked regular files in those distribution
paths before calling the original fixture builder. Verify the complete staged
path and content digest against the same components of the candidate ZIP and
tar.gz before and after collection. Both must equal
`3e39f63a26b0fce952f0ccedf211c7e7956295340c63de85b577b9011c670d7d`.
The remaining four plugin files are outside this CLI and Skill test.

Use the [original plan](BUDGET-RECOVERY-PLAN-2026-12-12.md), prompt, cases,
order, limits and scoring. Run once per case and retain the separate sample
regardless of outcome. The two samples share development tasks and cannot
be pooled as independent task coverage.
