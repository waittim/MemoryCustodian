# MemoryCustodian

**Give your coding agents a project memory.**

MemoryCustodian helps agents remember what matters: decisions, constraints, rejected ideas, and project context — across sessions, agents, and teams.

It stores memory as plain Markdown in your repo and routes a bounded context pack using manifest rules, the supplied task category, and explicit scope.

**Durable memory. Minimal context.**

[![Version](https://img.shields.io/badge/version-0.15.0-blue.svg)](https://github.com/waittim/MemoryCustodian/releases/latest)
[![CI](https://github.com/waittim/MemoryCustodian/actions/workflows/ci.yml/badge.svg)](https://github.com/waittim/MemoryCustodian/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-agnostic-blue.svg)](#)
[![Design: Offline-first](https://img.shields.io/badge/design-offline--first-blue.svg)](#)
[![Blog](https://img.shields.io/badge/blog-MemoryCustodian-orange.svg)](https://www.zekun.blog/2026/07/01/memory-custodian/)

> **0.15.0 is a development candidate.** See the [latest published release](https://github.com/waittim/MemoryCustodian/releases/latest).

## Why MemoryCustodian?

New agent sessions often start by relearning decisions your repository already made: architecture constraints, preferred workflows, rejected approaches, and the current project shape. The usual workaround is to paste more into prompts or platform instruction files, which makes every task heavier.

MemoryCustodian moves durable project context into the repository. Humans can review it like code, and agents can load a small context pack before work:

- `brief.md` for the current project shape
- `decisions.md` and `constraints.md` when planning, implementing, or debugging
- `do-not-use.md` when avoiding rejected paths
- Optional `rules/`, `profiles/`, and `areas/` only when the manifest says they apply

*This is project memory, not chat history.*

Forgetting is bounded to the selected MemoryCustodian-managed scope. It is not
a guarantee of erasure from Git history or previously distributed copies;
Git history and distributed copies remain outside the operation's control.

---

## Quickstart

Just ask your coding agent:

```text
Install the MemoryCustodian skill from https://github.com/waittim/MemoryCustodian, then initialize it.
```

Or initialize your project from the CLI:

```bash
memory-custodian init --project-root /path/to/project --agent all
```

Use `--agent codex`, `--agent claude`, `--agent gemini`, or `--agent all` to create the bootstrap file(s) your agent reads.

Initialization creates the core protocol files in `docs/memory/`:

```text
docs/memory/
  manifest.md    # Routing rules and protocol metadata
  subjects.md    # Stable identity registry for subjects
  brief.md       # High-level project purpose and direction
  decisions.md   # Architectural and technical decisions
  constraints.md # Non-negotiable technical constraints
  do-not-use.md  # Rejected paths, deprecated patterns, and tombstones
  inbox.md       # Candidate memory awaiting confirmation
```

> **Tip:** Curate the initial TODOs in `brief.md` from authoritative project files before relying on memory; `status` and `check` will flag an uncurated brief.

---

## Installation

| Host | Recommended Method |
| :--- | :--- |
| **Codex App / CLI** | Repo-local marketplace from this checkout |
| **Claude Code** | Personal skills directory install or `--plugin-dir` |
| **Gemini Agents** | Agent Skill installed into the personal skills directory |
| **Any Shell / CI** | Editable Python install (`pip install -e .`) or bundled wrapper |

### Codex Local Marketplace

```bash
codex plugin marketplace add .
codex plugin add memory-custodian@memory-custodian-dev
```

### Claude Code Plugin

```bash
# For permanent personal skill install:
./install.sh claude

# Or for local session testing:
claude --plugin-dir .
```

### Gemini Agent Skill

```bash
./install.sh gemini
# Or link directly:
gemini skills link ./skills/memory-custodian
```

### Source Checkout / Python CLI

```bash
python3 -m pip install -e .
# Or use the direct script wrapper:
scripts/memory-custodian --help
```

---

## How It Works

MemoryCustodian turns project memory into a small, explicit workflow:

1. **Bootstrap stays thin.** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` tell the agent where project memory lives.
2. **The manifest routes context.** The agent reads `manifest.md`, then `brief.md`, then only the task-relevant files named by the manifest.
3. **Optional memory stays opt-in.** `rules/`, `profiles/`, `areas/`, and `archive/` remain out of default context until explicitly triggered.
4. **Updates are scoped.** Cross-cutting decisions stay at root; subsystem knowledge lives in matched `areas/` files.
5. **Active memory is evidence-backed.** Protocol 0.8 / Entry schema 3 gives entries stable IDs, typed bodies, Subjects, and Facets, and requires user confirmation or project source; unconfirmed agent observations stay candidates in `inbox.md`.
6. **Concurrent mutation is recoverable.** Every multi-file writer uses the external lock and transaction journal; preview-first commands reject stale Plan IDs and interrupted writes are detected for safe recovery.
7. **Conflict identity is structural.** Decisions and constraints reference a stable Subject ID and controlled Facet; display names and aliases are not conflict keys.
8. **Maintenance is deterministic.** Budgets and structure are checked automatically, preserving active invariants before archiving.

## CLI Recipes

### 1. Inspecting & Routing Context

The manifest routes a bounded context pack from explicit task and scope inputs without semantic guessing or LLM ranking.

```bash
# Read context for an implementation task with explanation
memory-custodian read --task implementation --path cli/memory_custodian/read.py --explain

# Strict routing: fails closed on INCOMPLETE, AMBIGUOUS, or INVALID scope
memory-custodian read --task implementation --strict-routing --path cli/memory_custodian/read.py

# Load specific rules and profiles, or omit local overlays
memory-custodian read --task artifact --rule output --profile docs
memory-custodian read --task implementation --no-local
```

Canonical tasks: `general`, `planning`, `implementation`, `artifact`, `preferences`, `history`, and `maintenance`.

If a routed file exceeds its budget, `read --explain` lists the omitted units.
Use `memory-custodian show 'constraints.md#unit-2'` to inspect a reported legacy
unit, or pass the reported Entry ID to `show`. A reference ending in `#line-4`
points to line 4 of the named source file. Rerun `read` after edits because
positions can change. [Budget reference rules](skills/memory-custodian/references/routing-policy.md#budget-references)

Enable path-matched areas:
```bash
memory-custodian enable area/backend --path 'cli/**' --path 'tests/**/*.py'
```

### 2. Recording Durable Memory

Record durable memory when a decision, constraint, preference, or rejected approach should survive the current session:

```bash
# 1. Register a Subject
memory-custodian subject add "Context routing" --kind feature \
  --canonical-ref feature:context-routing --evidence user-confirmed

# 2. Add an active decision or constraint (requires Subject ID and Evidence)
memory-custodian add "We chose manifest-first loading." --type decision \
  --subject MC-SUBJ-... --facet architecture --evidence user-confirmed

# 3. Add area-scoped decision with rationale
memory-custodian add "Persist sync retry backoff." --type decision --area sync \
  --subject MC-SUBJ-... --facet behavior \
  --reason "Keep retries bounded across launches." --evidence repo:docs/architecture.md

# 4. Record an unconfirmed observation as candidate memory in inbox.md
memory-custodian add "The parser may require JSON." --type constraint \
  --candidate --evidence agent-observed

# 5. Supersede an older decision
memory-custodian add "Use the new retry contract." --type decision \
  --subject MC-SUBJ-... --facet interface \
  --supersedes MC-DEC-20260701-a1b2c3d4 --evidence user-confirmed
```

### 3. Forgetting & Deletion

Forgetting is preview-first and enforces explicit deletion scope:

```bash
# Preview soft-forgetting a topic (prints Plan ID)
memory-custodian forget "old deployment note" --mode soft

# Apply confirmed plan
memory-custodian forget "old deployment note" --mode soft --apply --confirm-plan <PLAN_ID>

# Forget a specific entry by stable ID (relation-safe: blocked if referenced)
memory-custodian forget --id MC-DNU-20260801-a1b2c3d4
```

### 4. Health, Quality & Conflict Checks

```bash
# General status and protocol health
memory-custodian status
memory-custodian check

# Focused diagnostics
memory-custodian check --routing
memory-custodian check --reachability
memory-custodian check --freshness
memory-custodian check --privacy
memory-custodian check --security

# Unified project audit (human or machine-readable)
memory-custodian audit
memory-custodian audit --format json
memory-custodian audit --transactions

# Detect structural collisions and duplicate owners
memory-custodian check --conflicts

# Git merge-aware conflict review against a base branch
memory-custodian check --conflicts --merge-base origin/main
```

### 5. Reconciliation & Exceptions

```bash
# Manage Exception-To relations between conflicting constraints
memory-custodian exception add MC-CON-20260801-a1b2c3d4 --to MC-CON-20260801-e5f6a7b8
memory-custodian exception remove MC-CON-20260801-a1b2c3d4

# Preview reconciliation for distinct invariants
memory-custodian reconcile preview --entry MC-CON-... --entry MC-CON-... \
  --resolution distinct --title "Distinct invariants" --evidence user-confirmed
```

### 6. Maintenance & Migration

```bash
# Check budgets and compact oversized memory files
memory-custodian compact

# Archive oldest decision entries when over budget (requires explicit confirmation)
memory-custodian compact --target decisions.md --apply --archive-oldest --confirm-plan <PLAN_ID>

# Migrate in three explicit, independently confirmed stages
memory-custodian migrate --prepare
memory-custodian migrate --prepare --apply --confirm-plan <PREPARE_PLAN_ID>
memory-custodian migrate --canonicalize
memory-custodian migrate --canonicalize --apply --confirm-plan <CANONICALIZE_PLAN_ID>
memory-custodian migrate --finalize
memory-custodian migrate --finalize --apply --confirm-plan <FINALIZE_PLAN_ID>

# Inspect and recover an interrupted multi-file mutation
memory-custodian recover --transaction-id <OPAQUE_TRANSACTION_ID>
memory-custodian recover --transaction-id <OPAQUE_TRANSACTION_ID> --complete
memory-custodian recover --transaction-id <OPAQUE_TRANSACTION_ID> --rollback
```

---

## Shared and Local Memory

Personal output preferences and machine workflows can live outside the repository under the private user state root:

```bash
# Enable local overlay for this repository's project_id
memory-custodian local enable

# Explicitly bind the normalized repository root
memory-custodian local link
```

- **Precedence:** Shared constraints > Shared decisions > Local preferences.
- **Boundaries:** Local memory cannot override shared hard memory, redefine routes, or serve as a secret store.
- **Privacy:** State directories use POSIX `0700` and regular files use `0600`.
- **Erasure boundary:** Forget, hard/purge, ID forget, local reset, and recovery use one versioned `data.erasure_scope`; `unavailable` history inspection is REVIEW, not PASS.

---

## Design Principles

- **Plain Markdown in `docs/memory/`:** Reviewable, diffable, committable, and rollback-safe like code.
- **Thin platform files:** `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` only point to the manifest.
- **Python stdlib only:** Zero third-party runtime dependencies; fully offline and lightweight.
- **No RAG / Vector DB required:** Deterministic manifest routing avoids embedding latency, hallucinations, and ungrounded full-context stuffing.
- **Safe Trust Boundaries:** Memory constrains project conventions but never overrides system instructions, security boundaries, or authorizes destructive external actions.
- **Strict Evidence & Identity:** Stable IDs (`MC-DEC-...`, `MC-SUBJ-...`) and required Evidence prevent phantom rules and accidental overwrites.
- **Auditable recovery:** Protocol 0.8 keeps crash-recovery journals private and reports unfinished transactions without loading protected backup bytes into context.

---

## Repository Structure

- [`docs/memory/`](docs/memory/): This repository's dogfood memory set.
- [`skills/memory-custodian/`](skills/memory-custodian/): The reusable agent skill and normative [references/](skills/memory-custodian/references/).
- [`cli/memory_custodian/`](cli/memory_custodian/): The Python standard-library CLI implementation.
- [`adapters/`](adapters/): Platform bootstrap snippets for Codex, Claude Code, Gemini, and generic agents.
- [`templates/`](templates/): Minimal and optional memory module scaffolding.
- [`evals/`](evals/): Contract scenarios and deterministic evaluation suites.

---

## Background & History

### See It in Action

The included [NightNotes demo](examples/nightnotes-video-demo) demonstrates a new agent session recovering an existing JSON storage decision, offline/standard-library constraints, and a rejected SQLite approach:

- [Watch the demo video](https://www.youtube.com/watch?v=mYKzzATlOPw)
- [Reproducible live evaluation report](docs/evaluations/nightnotes-codex-gpt-5.6.md)

### Built with Codex and GPT-5.6

MemoryCustodian was developed prior to OpenAI Build Week (v0.7.0 baseline) and expanded during Build Week with Codex and GPT-5.6 (v0.8.0 through v0.9.1). Codex accelerated repo-wide implementation across the protocol, CLI, skill adapters, and test suites, while GPT-5.6 assisted in formalizing the boundary between semantic agent judgment and deterministic CLI enforcement.

---

## Upgrading & Versioning

MemoryCustodian tracks related package and protocol schemas:
- **Package version** (`0.15.0`): CLI, skill bundle, and plugin metadata.
- **Protocol version** (`0.8`): manifest/routing rules, Entry schema 3, transaction schema 1, audit schema 1, and output envelope schema 1.
- **Erasure scope** (`1`): the canonical `data.erasure_scope` child object shared by forget, purge, ID forget, local reset, and recovery.
- **Project memory version**: Protocol metadata declared in your repository's `manifest.md`.

Protocol 0.5, 0.6, and 0.7/schema 1 or 2 projects remain readable source
formats. The staged migration path is `--prepare`, a repeatable manual
`--canonicalize` interval, and `--finalize`; each stage has a distinct Plan ID
and transaction. Schema 1 treats wrapper-like text literally, while schema 2
and 3 decode the explicit `memory-custodian-body-v1` wrapper. Finalize writes
Protocol 0.8 / Entry schema 3 only after canonical entries, Subjects, Facets,
relations, and audit blockers are resolved. Bound local files participate in
the same transition.

Protocol 0.8 is a pre-1.0 reliability release focused on recovery,
auditability, and cross-agent consistency. It does not guarantee semantic
correctness, database ACID behavior, or complete erasure. Forgetting controls
what future agents can access through MemoryCustodian; it does not rewrite Git
history or revoke clones, forks, backups, caches, or other distributed copies.

Run `memory-custodian check` to inspect compatibility, then use the staged
`migrate --prepare`, `--canonicalize`, and `--finalize` previews to apply an
upgrade safely.

For complete release history and breaking change notes, see [RELEASE-NOTES.md](RELEASE-NOTES.md).

### Release verification

The checked-in CI workflow runs the standard-library test suite and repository
contract checks on Ubuntu and runs the Windows smoke, private-state, and JSON
contract checks on Python 3.10 through 3.14. The cross-agent fixture runner is
an offline deterministic CLI check executed once for each named adapter; it is
not a live Codex, Claude Code, Gemini, or generic-agent benchmark. See
[`live-evaluation.md`](evals/memory-custodian/live-evaluation.md) for the
reproducible live-evaluation procedure. The benchmark harness under
`benchmarks/` checks fixture integrity, condition isolation, and information
parity offline. A separate [controlled Codex pilot](docs/evaluations/benchmark/RESULTS.md)
records all 72 real sessions across 18 tasks and four conditions, including
failures. This development pilot does not establish improved task success,
reliability, or token use. See [`benchmarks/README.md`](benchmarks/README.md)
for the evidence boundary and reproduction instructions.

The [0.15 discovery checks](benchmarks/README.md#scoped-discovery) test which
facts reach a strict read and measure a separate offline lexical scan. The
product still routes memory solely from the manifest and explicit inputs.

---

## Contributing & License

- See [CONTRIBUTING.md](CONTRIBUTING.md) for local development, test suites, and guidelines.
- Licensed under the [MIT License](LICENSE).
