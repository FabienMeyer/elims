# Factory token and execution optimization

This page describes how the software factory keeps plan usage, context size,
and run time low, and how to measure the effect. It adds to
[AFK implementation](afk-implementation.md). No measure here removes a chapter,
an independent reviewer or verifier, or a human gate.

## Verified Claude Code behavior

These facts come from the Claude Code documentation (skills, model
configuration, CLI reference) and were checked against Claude Code 2.1.347:

- A skill's `model` and `effort` apply only when the skill starts the turn with
  `/name` or runs as a forked subagent (`context: fork`). A skill that another
  skill invokes inline keeps the session model.
- A forked skill gets its skill text and arguments as its prompt. It does not
  see the conversation history of the session that started it.
- Opus 5.5, Sonnet 5.5, and Haiku 5.5 default to `medium` effort. A subagent on
  another model than the session does not inherit the session effort.
  `CLAUDE_CODE_EFFORT_LEVEL` overrides every skill level.
- `--strict-mcp-config` without `--mcp-config` starts no MCP server.
- `ANTHROPIC_BASE_URL` sends every request of a session, subagents included,
  to one backend. Claude Code does not switch to another backend when that one
  fails.

## Usage metrics

The runners record one `elims-metrics` comment per delivery run (schema 2,
`shared/scripts/usage_metrics.py`). Per chapter:

| Field | Meaning |
| --- | --- |
| `uncached_input_tokens`, `cache_creation_tokens`, `cache_read_tokens`, `output_tokens` | Token kinds of the session. |
| `models` | Tokens and cost per model that really ran, forked skills and subagents included. |
| `api_equivalent_cost_usd` | The cost that Claude Code reports: what the tokens would cost on the API. `null` means not reported, which is different from `0`. |
| `effort`, `orchestrator_model` | The orchestrator's declared effort and model (`CLAUDE_CODE_EFFORT_LEVEL` wins when set). |
| `attempt` | The chapter attempt of the recovery manifest; above 1 is a retry. |
| `rounds`, `rounds_observed` | Correction rounds that the orchestrator reported, and the rounds counted from the session log (reviewer invocations minus one). |
| `ai_calls` | Skills and subagents that the session started. |

The run record adds `billing` (`api`, `subscription`, or `unknown`, from the
credentials), `scope`, and `change_factors`. On a subscription the
API-equivalent cost measures plan consumption; nobody is billed that amount.
Claude Code does not report the share of the subscription limit that a session
used, so no field claims it.

Schema 1 records (before this change) have `input_tokens` (uncached input plus
cache writes), `cached_tokens`, and sometimes `cost_usd`. The report maps them
to the new fields, so their "uncached input" includes cache writes.

The weekly **ELIMS factory report** shows the token kinds, cost, AI calls,
effort, and models per chapter, the cost per accepted leaf (all runs, failed
ones included, divided by the accepted leaves), and the first-pass acceptance
(leaves whose first run was accepted with no correction round). It names the
chapter with the most plan usage by API-equivalent cost, or by price-weighted
tokens (input 1, cache write 1.25, cache read 0.1, output 5) when a session
reported no cost.

## Check runner

`shared/scripts/run_check.py` runs one check and prints a short JSON result:

```bash
uv run python .claude/skills/sw-factory/skills/shared/scripts/run_check.py \
    --name backend-tests -- uv run pytest -q --tb=short backend/tests
```

- It exits with the command's exit code (124 after `--timeout`, 127 when the
  command does not exist) and stops child processes on a timeout, on Windows
  too.
- The complete output goes to `artifacts/checks/<name>-<time>.log` with known
  token formats and the values of secret-named environment variables replaced
  by `[REDACTED]`. The result names the log and its SHA-256 digest.
- The result has the test counts and the failure lines with context, found by
  pattern (pytest, Vitest, Playwright, ruff, mypy, TypeScript, tracebacks). It
  shows the tail only when no pattern matches.

### Evidence reuse

`--reuse --inputs <paths>` returns an earlier passing result when its key is
unchanged. The key is the SHA-256 of the exact command, the working directory,
the content of every input file (tracked and untracked, not ignored), the
dependency manifests and lockfiles, the Python version and platform, and the
values of `--env` variables. Any change gives a new key, so the check runs
again. Failures are never reused. Reuse is off unless asked for, and the
delivery runner sets `ELIMS_CHECK_REUSE=off` for Chapter 6 and 8 sessions, so
verification and acceptance evidence is always fresh. Reuse never replaces an
independent review, a verification, or a human acceptance.

## Reviewer context

`shared/scripts/review_context.py` builds the packet that the Chapter 5 and 6
orchestrators give `/code-reviewer` and `/technical-verifier`: approved artifact
paths with digests, the review anchor (same fields as `review_anchor.py`), the
changed files with line counts, and evidence paths. It holds no file content
and no diff text, and it refuses session logs, correction logs, and runner
reports, which carry the implementer's reasoning. The reviewer still
recomputes the anchor and reads any other file it needs.

## Model delegation

`shared/scripts/delegate.py` routes side tasks through the tiers
`deterministic`, `local`, `haiku`, `sonnet`, `opus`:

| Task | Tiers | Validation of a local answer |
| --- | --- | --- |
| `summarize-log` | deterministic, local, haiku | At most 15 lines; every `file:line` must appear in the log. |
| `classify-failure` | local, haiku | Exactly one allowed label. |
| `explore-code` | local, haiku | Every named path must exist. |
| `draft-docs` | local, sonnet | Marked as a draft for review. |
| Architecture, code review, technical and security verification, system validation, acceptance recording | The model of the skill's `SKILL.md` | Never local; `delegate.py run` refuses them. |

An invalid or unavailable local answer returns `escalate` with the next tier.
`delegate.py` calls no cloud model: the caller decides on the escalation. It
uses the Ollama chat API directly, which is enough for these single-shot tasks
and avoids starting a full Claude Code session on the local model.

## Local Ollama sessions

See [Local models](local-models.md) for the launcher preflight, the local-only
mode, and the guard that keeps factory skills off local sessions.

## Deterministic orchestration audit

Most gate logic already runs in Python. This table records which steps of each
chapter need a language model and which do not.

| Chapter | Operation | Executor |
| --- | --- | --- |
| 1 to 3 | Workflow-profile and change assessment, PRD validation | Python (`assess_change.py`, `validate_workflow.py`) |
| 1 to 3 | Shaping the PRD, specification, ADR; product review | Model: semantic judgment |
| 4 | Plan approval, publication, label waves, retries | Python (`flow.py`, `afk_planning.py`, `github_issue.py`, `github_labels.py`) |
| 4 | Issue shaping and review; mapping a plan section to an issue body | Model: semantic judgment and free-form plan text |
| 5 | Red state, review anchor, recovery manifest, chapter transitions | Python (`red_state.py`, `review_anchor.py`, `run_manifest.py`, `afk_delivery.py`) |
| 5 | Correction-round counting | Python since this change (`rounds_observed` from the session log); the orchestrator's `ROUNDS` line stays as a cross-check |
| 5 | Reviewer context | Python since this change (`review_context.py`) |
| 5 | Tests, implementation, refactoring, code review | Model |
| 6 | Verification receipt checks, security assessment inputs | Python (`assess_verification.py`, `assess_security.py`) |
| 6 | Technical, security, and electronics verification; system validation | Model |
| 7 | Documentation assessment | Python (`assess_documentation.py`) |
| 7 | Writing and reviewing documentation | Model |
| 8 | Merge readiness, acceptance labels and receipts | Python (`merge_readiness.py`, `github_acceptance.py`, `flow.py accept`) |
| 8 | Mapping a human's free-text result to acceptance criteria | Model (Haiku, low effort); kept because the input is free text |
| All | Verdict parsing and routing, follow-up and lesson collection, metrics | Python (`afk_delivery.py`, `follow_ups.py`, `learn.py`, `usage_metrics.py`) |

Candidates that stay with a model for now, with the reason:

- Structured issue publication: the scripts already do every mutation; the
  model reads the free-form plan. A schema for issue plans would let a script
  publish alone, but it changes the plan format and needs its own definition.
- Acceptance result recording: a structured result form would make it
  deterministic; today the human answers in free text.

## Persistent context audit

| Item | Size | Finding | Action |
| --- | --- | --- | --- |
| `CLAUDE.md` | 6.1 KB | The planning and delivery workflow description repeated this page and AFK implementation. | Replaced by a pointer; the normative rules stay. |
| Skills | 6 to 11 KB each | Shared rules are referenced, not copied. Loaded only when invoked. | None. |
| Shared rules | 54 KB in all | Loaded on demand by the skills that cite them. | `context-reporting.md` was removed in Part A. |
| Agents (`backend-reviewer`, `frontend-reviewer`, `build-error-resolver`) | Small | Reference the shared checklists. | None. |
| MCP | Playwright | Tool definitions load in every session that starts the server. | Loaded only in Chapters 6 and 8 (Part A). |

Prompt cache: the cached prefix of a session is its system prompt, tools,
`CLAUDE.md`, and loaded skills. The runner keeps them stable within a session.
Sessions of different chapters have different tool sets (MCP only in 6 and 8)
and therefore separate caches; a chapter that runs longer than the cache
lifetime between turns writes its cache again.

## Evidence for model and effort changes

Every proposal to change a model or effort level must cite recorded cost
and quality data from real runs. In the pull request, link the run records
or benchmark snapshots and identify the chapter, current assignment,
proposed assignment, comparison windows and number of accepted leaves.

Compare similar work. Show API-equivalent cost per accepted leaf alongside
first-pass acceptance, correction rounds and verification completeness.
Include failed attempts in the cost and disclose missing prices. A missing
price is unknown. If either window lacks sufficient comparable runs, keep
the current assignment and describe what evidence is missing. Offline
regression results can supplement the comparison but cannot establish a
cost or quality improvement in production.

## Benchmark

`shared/scripts/benchmark.py` compares two windows of recorded runs, grouped by
leaf kind (`hardware`, or the title scope such as `backend`, `frontend`,
`database`, `docs`):

```bash
uv run python .claude/skills/sw-factory/skills/shared/scripts/benchmark.py snapshot \
    --repo FabienMeyer/elims --since 2026-11-01 --until 2026-12-15 --output artifacts/benchmark/baseline.json
uv run python .claude/skills/sw-factory/skills/shared/scripts/benchmark.py snapshot \
    --repo FabienMeyer/elims --since 2026-12-16 --output artifacts/benchmark/candidate.json
uv run python .claude/skills/sw-factory/skills/shared/scripts/benchmark.py compare \
    artifacts/benchmark/baseline.json artifacts/benchmark/candidate.json
```

It measures tokens by kind, API-equivalent cost per accepted leaf, run time,
AI calls, correction rounds, first-pass acceptance, and verification
completeness (accepted leaves whose Chapters 6 and 7 recorded their success
verdict). A group with fewer than three accepted leaves in a window is marked
as insufficient data and no change is claimed for it. The benchmark runs no
Claude session; it measures only what real runs recorded.

## Offline regression catalogue

Run the same check as the CI lint job from the repository root with the
development dependencies installed.

```bash
uv run --no-sync python .claude/skills/sw-factory/skills/shared/scripts/workflow_evals.py
```

The default command runs the five policy examples and the Wave A–D
regression catalogue in `.claude/evals/regression/catalogue.json`.
Passing an explicit policy file runs only those policy examples.
The plugin suite also discovers the underlying tests and checks the
catalogue format. CI already invokes the default command on pull requests
and pushes to main.

Each row binds a SPEC-003 acceptance criterion and family to one pytest
function. The 87 cases include 48 blocking checks across permission
violations, gate bypasses, prompt injection and stale evidence. Each must
reject the unsafe input. Tests can include positive controls. Recovery and
isolation cases also verify safe continuations and configuration constraints.
The merge cases exercise `flow.merge_check` with offline GitHub fixtures.
The reviewer cases execute the guard arguments from the Chapter 5–7
orchestrators in disposable Git worktrees.
AC-18 exercises the repeated mutation rule shared with AC-33.

Read `regression.blocking_cases` for passed and total cases by family.
A parameterized case counts once after all its variants pass. Missing,
skipped, expected-failure and failed tests prevent a passing result.
Run the named test directly with pytest to investigate a failure.

The runner disables plugin autoload, restricts subprocesses to Git with
local transport and blocks Python socket connections. Cases use fixtures
and temporary repositories. They do not require a model or a GitHub token.
These checks do not replace hosted permission checks, live skill invocation
or end-to-end qualification.

## Rollback

Every measure can be reverted on its own:

- Metrics: older readers ignore the new fields; schema 1 names are still
  written.
- Check runner, reviewer packet, delegation, benchmark: new scripts; revert the
  rule and skill lines that cite them.
- Local launchers: revert `scripts/claude-local.*`, `local_model.py`, and
  `.claude/local-session.settings.json`.
- `CLAUDE.md`: restore the removed workflow paragraphs.
