---
id: SPEC-003
title: Software factory v2 harness hardening and parallel delivery
status: proposed
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-16
approved_by: null
approved_at: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_prd: PRD-003
related_decisions: [ADR-003]
related_change_brief: docs/product/changes/CHANGE-003/brief.md
policy_version: 1.8.0
workflow_profile: critical
---

## Summary

This specification defines the observable behavior for PRD-003. It contains:

- the execution profiles and their write scopes;
- the credential rules for sessions and privileged workflow steps;
- the authenticated gate rules;
- the post-session checks and the session outcome states;
- the durable checkpoint rules;
- the parallel scheduling, merge, and Chapter 6 rules;
- the run record, the summary, and the evaluation levels.

## Terms and representations

| Domain term | Meaning | Model, API, or UI representation | Boundary example |
| --- | --- | --- | --- |
| Session | One headless Claude Code process for one chapter | `claude -p` child of the runner | A forked skill inside it is not a session |
| Trusted runner | Runner code and policy loaded from the base commit | Read-only copy of `.claude/skills/sw-factory` at the base SHA | The leaf branch copy is untrusted |
| Protected path | A path that controls gates, policy, hooks, workflows, or checkers | List in `workflow_policy.py` | `pyproject.toml` `[tool.coverage]` is protected; `[project]` is not |
| Write scope | The paths that one execution profile may change | Profile table below | A reviewer has an empty write scope |
| Gate record | An approval, acceptance, or limitations acceptance | Frontmatter fields or receipt JSON plus an authenticated GitHub action | A file edit alone is not a gate record |
| Outcome state | How a session ended | `verdict`, `transient`, `max-turns`, `timeout`, `cancelled`, `error`, `harness-error` | A success without a verdict line is `error` |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PR-1 | Permissions and access control | AC-1, AC-2 |
| PR-2 | Permissions and access control | AC-3 |
| PR-3 | Business rules: gates | AC-4, AC-5 |
| PR-4 | Business rules: post-session checks | AC-6, AC-7 |
| PR-5 | Business rules: risk | AC-8 |
| PR-6 | Security and privacy | AC-9, AC-10, AC-11 |
| PR-7 | Workflows: run identity | AC-12, AC-13 |
| PR-8 | Workflows: outcome states | AC-14, AC-15, AC-16 |
| PR-9 | Workflows: checkpoints | AC-17, AC-18 |
| PR-10 | Business rules: definition validation | AC-19, AC-20 |
| PR-11 | Workflows: horizontal scheduling | AC-21, AC-22, AC-23 |
| PR-12 | Workflows: Chapter 6 | AC-24, AC-25 |
| PR-13 | Observability | AC-26, AC-27 |
| PR-14 | Evaluation levels | AC-28 |
| PR-15 | Evaluation levels | AC-29 |

## Workflows and state transitions

### Session lifecycle

1. The runner loads policy and hooks from the base commit.
2. The runner starts the session with the profile's environment, a timeout,
   and `--max-turns`.
3. The runner reads the stream line by line, with a timestamp per line.
4. The runner reads `system/init`. If the `sw-factory` plugin is missing, or
   a plugin or a required MCP server has an error, the outcome is `error`.
5. At exit, the runner classifies the outcome from structured fields only:
   the result `subtype`, `is_error`, `api_error_status`, `system/api_retry`
   events, the exit code, and the timeout or signal.
6. The runner runs the post-session checks.
7. The runner records the session in the run manifest.
8. On any stop, the runner posts the leaf note first, then moves the Project
   status to Blocked.

### Outcome states

| State | Condition | Retry |
| --- | --- | --- |
| `verdict` | A `VERDICT:` line, exit 0, no error | Not applicable |
| `transient` | API retry exhausted with rate limit, overload, or server error; or no result event with a network error | Yes, within the budget |
| `max-turns` | Result subtype `error_max_turns` | Yes, once |
| `timeout` | The runner's timeout ended the session | Yes, once |
| `cancelled` | SIGTERM or SIGINT to the runner | Yes, within the budget |
| `error` | Any other end, including success without a verdict line | No |
| `harness-error` | The runner failed outside a session | No |

### Run identity

The first manifest event records the Claude Code version from
`claude --version`, the requested and actual models, the effort, the plugin
tree hash, the policy version, the permission mode, the turn limit, and the
prompt hash. A difference from the previous run's identity starts a new run.

### Checkpoints

- The runner pushes the leaf branch after each passing chapter, from Chapter 5
  onward.
- The manifest is stored on the ref `refs/elims/runs/<issue>` after each
  chapter. A new run reads it first.
- Mutation keys include the chapter attempt.
- A torn last line in `events.jsonl` is dropped and recorded as an event.

### Horizontal scheduling

- The claimed ownership set holds every leaf that is open with
  `rdy-to-implement`, across all plans.
- Ownership entries are normalized paths. Two entries overlap when one is a
  prefix of the other at a path boundary. Lockfiles and the changelog are
  always shared.
- An unknown dependency identifier, or a leaf missing from the dependency
  table, stops `waves` with an error.
- Merges into one integration branch run one at a time. A leaf merges only
  when its branch contains the current integration head and CI passed on that
  merge result.
- Before the feature pull request, the runner runs the technical verification
  on the integrated head.
- A failed merge posts a leaf note with class `merge-conflict` or
  `integration-failure` and moves the leaf to Blocked.

### Chapter 6

When `ELIMS_CH06_PARALLEL` is `1`, the orchestrator starts the technical,
security, and electronics verifiers that the contract needs at the same time,
on the same anchor. Each one writes its own receipt section file. The runner
aggregates the sections in a fixed order. The system validator starts only
after every mandatory verifier passes. When the flag is not `1`, the order is
the current sequential order. The technical verifier does not start the
electronics verifier.

## Business rules

### Execution profiles

| Profile | Write scope | GitHub credential in the session |
| --- | --- | --- |
| Analyst | `docs/product/**`, `docs/specifications/**`, `docs/decisions/**` | Read-only |
| Implementer | Leaf ownership paths and tests | Read-only |
| Independent reviewer | None | Read-only |
| Verification runner | Its receipt section file | Read-only |
| Security reviewer | Its receipt section file | Read-only |
| System validator | Its receipt section file | Read-only |
| Electronics specialist | `hardware/**` and its receipt section file | Read-only |
| Documentation writer | `docs/**` and package READMEs | Read-only |

The publisher step of planning is not a session profile. The runner performs
publication from the shaped plan.

### Post-session checks

- The runner compares the session's changes with the candidate before the
  session. A change outside the profile's write scope stops the chapter with a
  blocked verdict that names each path.
- A change to a protected path stops the chapter unless the leaf has the
  `infrastructure` factor. With that factor, the leaf keeps human acceptance.
- A reviewer session that changes the anchored tree invalidates its own
  review.

### Risk

The effective factors are the union of the declared factors and the factors
derived from changed paths. Derived rules: Alembic migrations give
`migration`; `.claude/**`, `.github/**`, and checker configuration give
`infrastructure`; `frontend/**` gives `user-interface`; authentication and
authorization modules give `security`. The profile and the acceptance gate
use the effective factors.

### Gates

- A gate record is valid only when GitHub shows an authenticated action by a
  login in `ELIMS_GATE_OWNERS` on the gate commit or pull request: an
  approving review, or the label `elims-approved` or `elims-accepted` applied
  by that login.
- The gate record holds the SHA-256 of the approved artifact. A later change
  of the artifact makes the record stale.
- `approved_by` values for automation identities are refused.
- While `ELIMS_AUTHENTICATED_GATES` is not `1`, the runner reports the
  missing authentication as a warning and keeps current behavior.

### Definition validation

`audit_skills.py` validates every skill, command, and agent file: YAML
frontmatter, known keys and value types, name rules, description length,
reference integrity, collisions with built-in commands, and calls from one
skill to a skill that refuses model invocation. Each rule has a negative
test.

## Inputs, outputs, and validation

- Inputs: the leaf issue, the plan, the approved artifacts, and repository
  variables.
- Outputs: the leaf branch, receipts, the run manifest on its ref, the
  metrics comment, and the uploaded logs.
- Repository variables: `CLAUDE_CODE_VERSION` is removed from the workflows;
  the version is a constant in the workflow file. New variables:
  `ELIMS_AUTHENTICATED_GATES`, `ELIMS_GATE_OWNERS`, `ELIMS_CH06_PARALLEL`,
  `ELIMS_DURABLE_RESUME`.

## Permissions and access control

- The session environment has no `ELIMS_AUTOMATION_TOKEN` value and no
  persisted checkout credential. `GH_TOKEN` in the session is the job's
  `GITHUB_TOKEN` with read permissions only.
- The runner keeps the PAT in its own process and passes it only to its own
  `git` and `gh` commands.
- Every workflow job that uses the PAT checks out the base SHA or `main` for
  the scripts it runs. Candidate code runs only without secrets.
- Notes and planning answers count only when the author login is in
  `ELIMS_GATE_OWNERS` or is the automation identity for notes.

## Failure behavior and edge cases

- A session that needs a GitHub write stops with a blocked verdict that asks
  the runner for the action. It does not fail silently.
- A missing manifest ref starts a new run.
- A dropped torn line is recorded, not hidden.
- If the integration head moves during a merge, the merge retries once after
  an update, then blocks.

## Data and migration impact

No database change. Existing manifests in `artifacts/` stay readable.
Existing approved artifacts stay valid; authenticated gates apply to new
approvals when the flag is on.

## Security and privacy

- The runner redacts known secret values and token patterns (`ghp_`,
  `github_pat_`, `sk-ant-`) from logs and comments before upload or posting.
- `guard_mcp.py` allows exact tool names per server. Playwright evaluate and
  code tools are denied in CI.
- `guard_gated_mutations.py` denies segments with command substitution,
  `eval`, `source`, interpreter `-c`, `env` with options, and `git -c alias`.
  It stays defense in depth, not a boundary.
- `kicad-happy` is pinned to a commit SHA.

## User-visible behavior and accessibility

No product user interface changes. Leaf comments and the status report show
the outcome state and the blocking reason in plain words.

## Compatibility and operational constraints

- Existing slash commands keep their names. `/status` gets the alias
  `/factory-status`.
- Each flag off restores current behavior.
- The default `ELIMS_MAX_PARALLEL` stays 1.

## Acceptance criteria

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC-1 | PR-1 | A delivery job | A session runs `env` and reads git credential configuration | No PAT value and no persisted credential are present |
| AC-2 | PR-1 | A session with `GH_TOKEN` | It tries a label, push, or Project write | GitHub refuses it |
| AC-3 | PR-2 | A leaf branch that changes `flow.py` | `elims-merge` runs | The job runs `flow.py` from the base SHA |
| AC-4 | PR-3 | Authenticated gates on | A session writes `status: approved` with the owner's name | The runner reports no valid approval |
| AC-5 | PR-3 | A valid approval | The approved artifact changes | The approval is stale |
| AC-6 | PR-4 | A Chapter 5 session | It changes `guard_gated_mutations.py` | The chapter stops blocked and names the path |
| AC-7 | PR-4 | A reviewer session | It changes any file | Its review is invalid |
| AC-8 | PR-5 | A plan declares `trivial` | The diff touches `backend/alembic/` | The effective profile keeps human acceptance |
| AC-9 | PR-6 | A retry note from a user outside the owner list | `flow.py retry` runs | The note is ignored |
| AC-10 | PR-6 | A log line with a PAT value | The log is written | The value is replaced with `[REDACTED]` |
| AC-11 | PR-6 | An MCP tool named `query_write` | The guard runs | It is denied |
| AC-12 | PR-7 | Any session | It starts | The manifest records version, models, effort, plugin hash, policy |
| AC-13 | PR-7 | The workflow files | They are linted | No `@latest` install of Claude Code |
| AC-14 | PR-8 | A success result whose text has `500 ms` | The outcome is classified | It is `error`, not `transient` |
| AC-15 | PR-8 | A text naming a verdict word without a `VERDICT:` line | The verdict is parsed | No verdict |
| AC-16 | PR-8 | `gh` fails after a push | The runner stops | The leaf has a `harness-error` note and Blocked status |
| AC-17 | PR-9 | Durable resume on and Chapter 5 passed | Chapter 6 stops transiently | The next run starts at Chapter 6 from the pushed branch |
| AC-18 | PR-9 | A completed status move in attempt 1 | Attempt 2 needs the same move | It runs |
| AC-19 | PR-10 | A skill with invalid YAML, a bad name, or a broken reference | `audit_skills.py` runs | It fails and names the file and rule |
| AC-20 | PR-10 | An orchestrator calls a skill with `disable-model-invocation: true` | `audit_skills.py` runs | It fails |
| AC-21 | PR-11 | Leaf A in delivery owns `backend/app` | Leaf B owns `backend/app/x.py` | B is not labelled |
| AC-22 | PR-11 | Two leaf PRs ready for one integration branch | Both reach merge | They merge one at a time, each on an up-to-date base |
| AC-23 | PR-11 | All leaves merged | The feature PR is prepared | Technical verification ran on the integrated head |
| AC-24 | PR-12 | Parallel Chapter 6 on | Security verifier result is missing | Chapter 6 is blocked |
| AC-25 | PR-12 | Parallel Chapter 6 on | All verifiers pass | System validation starts once, after them |
| AC-26 | PR-13 | A finished run | The record is read | Each agent has parent, skill, model, start, end, status, and evidence hashes |
| AC-27 | PR-13 | The weekly report | It runs | It shows critical path, time per chapter, correction loops, interventions |
| AC-28 | PR-14 | The eval catalogue | It runs | Cases are tagged L1 to L4, and L3 cases include planted defects |
| AC-29 | PR-15 | A model or effort change | It is proposed | It cites a benchmark result |

## Verification plan

### Minimum evidence contract

| Evidence | Required | Specification rationale | Acceptance criteria |
| --- | --- | --- | --- |
| Focused tests | yes | Each rule has unit tests first | AC-4 to AC-11, AC-14 to AC-22, AC-24 to AC-26 |
| Regression tests | yes | Plugin suite and deterministic evals | All |
| System validation | yes | Dry runs of runners and a test repository run | AC-1, AC-3, AC-12, AC-16, AC-17, AC-23 |
| Browser validation | no | No user interface | None |
| Security review | yes | Credentials and gates | AC-1 to AC-11 |
| Migration validation | no | No schema | None |
| Rollback validation | yes | Each flag off | AC-4, AC-17, AC-24 |
| Performance validation | no | Benchmark is a measure | AC-28 |
| Operational validation | yes | Workflows on GitHub | AC-2, AC-3, AC-13, AC-22 |
| Documentation review | yes | Operations docs change | All |
| Human acceptance | yes | Critical profile | All |

The contract is the minimum computed from the linked change brief. The
specification may strengthen it. A reduction requires a revised change brief
and its recorded human profile exception; specification text alone cannot
weaken the contract.

### Acceptance-to-evidence mapping

| Acceptance criterion | Evidence types | Environment or boundary | Required artifact |
| --- | --- | --- | --- |
| AC-1, AC-2 | System, security | GitHub Actions run with a stub session | Workflow log and receipt |
| AC-3, AC-22 | Operational | GitHub Actions on a test leaf | Workflow log |
| AC-4 to AC-21, AC-24 to AC-27 | Focused tests | pytest | Test report |
| AC-23 | System | Feature workflow dry run | Workflow log |
| AC-28, AC-29 | Evaluation | Eval runner | Eval report |

## Architecture questions

Answered in ADR-003: where trusted code comes from, how the credential is
split, how gates are authenticated, and how the runner is decomposed.

## Dependencies

- Token-optimization Part B for session metrics and the chapter loop.
- The external token-tool integration for new hooks.

## Assumption lifecycle

| State | Claim | Owner | Verification or mitigation | Resolution gate or reassessment | Consequence if false |
| --- | --- | --- | --- | --- | --- |
| Open | The PAT has no `workflow` scope | Fabien Meyer | Check the token settings | Before Wave A acceptance | Agents could change workflows |
| Open | A read-only `GITHUB_TOKEN` gives sessions the reads they need | Agent | Stub session test | Wave A system validation | Sessions need a narrower read token |
| Open | Skill `model:` overrides `--model` | Agent | Runtime check | Wave B | Metrics record the wrong model |

## Open questions

- Credential split approval (see PRD-003).
- Evaluation budget approval (see PRD-003).

## Decisions

```text
[AGENT-DECISION] D-1: Where to store the durable manifest?
- Options: `refs/elims/runs/<issue>`; download the previous artifact; commit on the leaf branch
- Choice: a dedicated ref
- Reason: survives artifact expiry and stays out of the leaf diff and anchor
- Reversal: move the reader to another store
```

```text
[AGENT-DECISION] D-2: Ownership overlap rule?
- Options: exact strings; path prefixes; globs
- Choice: path prefixes plus always-shared lockfiles
- Reason: matches how plans write ownership today
- Reversal: add glob support later
```

## Approval

Pending human definition approval.

## Implementation evidence
