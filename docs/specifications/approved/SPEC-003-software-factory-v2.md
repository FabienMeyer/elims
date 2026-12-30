---
id: SPEC-003
title: Software factory v2 harness hardening
status: approved
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-28
approved_by: Fabien Meyer
approved_at: 2026-12-16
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
- the merge-failure and Chapter 6 ordering rules;
- the run record, the summary, and the evaluation levels.

## Terms and representations

| Domain term | Meaning | Model, API, or UI representation | Boundary example |
| --- | --- | --- | --- |
| Session | One headless Claude Code process for one chapter | `claude -p` child of the runner | A forked skill inside it is not a session |
| Trusted runner | Runner code and policy loaded from a trusted revision | Read-only copy of `.claude/skills/sw-factory` selected under PR-2 | Leaf and integration branch copies are untrusted |
| Protected path | A path that controls gates, policy, hooks, workflows, or checkers | List in `workflow_policy.py` | `pyproject.toml` `[tool.coverage]` is protected; `[project]` is not |
| Write scope | The paths that one execution profile may change | Profile table below | A reviewer has an empty write scope |
| Gate record | An approval, acceptance, or limitations acceptance | Frontmatter fields or receipt JSON plus an authenticated GitHub action | A file edit alone is not a gate record |
| Outcome state | How a session ended | `verdict`, `transient`, `max-turns`, `timeout`, `cancelled`, `error`, `harness-error` | A success without a verdict line is `error` |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PR-1 | Permissions and access control | AC-1, AC-2 |
| PR-2 | Permissions and access control | AC-3 |
| PR-3 | Business rules: gates | AC-4, AC-5, AC-30 |
| PR-4 | Business rules: post-session checks | AC-6, AC-7, AC-31 |
| PR-5 | Business rules: risk | AC-8 |
| PR-6 | Security and privacy | AC-9, AC-10, AC-11, AC-32 |
| PR-7 | Workflows: run identity | AC-12, AC-13 |
| PR-8 | Workflows: outcome states | AC-14, AC-15, AC-16 |
| PR-9 | Workflows: checkpoints | AC-17, AC-18, AC-33 |
| PR-10 | Business rules: definition validation | AC-19, AC-20, AC-34 |
| PR-8 | Workflows: merge failure; Chapter 6 | AC-21, AC-22 |
| PR-11 | Observability | AC-23, AC-24 |
| PR-12 | Evaluation levels | AC-25 |
| PR-13 | Evaluation levels | AC-26 |
| QE-2 | Business rules: post-session checks; Evaluation levels | AC-35 |
| QE-4 | Compatibility and operational constraints | AC-28, AC-29 |
| QE-8 | Business rules: post-session checks | AC-27 |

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
tree hash, the policy version, the permission mode, the turn limit, the
prompt hash, and which external token tools were active. A difference from
the previous run's identity starts a new run. Session usage keeps the fields
of `usage_metrics.py` (schema 2) and adds per-agent timing, parent links,
`permission_denials`, and `system/api_retry` counts.

### Checkpoints

- The runner pushes the leaf branch after each passing chapter, from Chapter 5
  onward.
- The manifest is stored on the ref `refs/elims/runs/<issue>` after each
  chapter, with its secrets redacted (see Security and privacy). A new run
  reads it first. The owner approved this store (Decision D-1).
- Mutation keys include the chapter attempt.
- A resume of an interrupted chapter reuses the attempt of that chapter. Only
  an explicit retry (`flow.py retry`) adds one to the attempt. A resume
  repeats no mutation that its manifest records as done.
- A torn last line in `events.jsonl` is dropped and recorded as an event.

### Merge failure

- `ELIMS_MAX_PARALLEL` stays 1. Leaves are delivered one at a time.
- A failed merge into the integration branch posts a leaf note with class
  `merge-conflict` or `integration-failure` and moves the leaf to Blocked, so
  the leaf does not hold the delivery slot without a reason.

### Chapter 6

The verifiers run in order, as today. The orchestrator alone starts the
electronics verifier. The technical verifier does not start it, so it runs at
most once per chapter.

## Business rules

### Execution profiles

| Profile | Write scope | GitHub credential in the session |
| --- | --- | --- |
| Analyst | `docs/product/**`, `docs/specifications/**`, `docs/decisions/**` | Read-only |
| Implementer | Leaf ownership paths, tests and the current leaf matrix | Read-only |
| Independent reviewer | None | Read-only |
| Verification runner | Its receipt section file, the current leaf matrix and its required security receipt | Read-only |
| Security reviewer | Its receipt section file | Read-only |
| System validator | Its receipt section file | Read-only |
| Electronics specialist | `hardware/**` and its receipt section file | Read-only |
| Documentation writer | `docs/**`, package READMEs and affected component Markdown pages | Read-only |

The owner-approved amendments for SFV2-001 and SFV2-046 apply as follows.

- Chapters 5 and 6 may update only the current matrix at
  `docs/product/traceability/<plan-local leaf ID>.md`. Chapter 6 may also write
  `docs/product/traceability/ISSUE-<GitHub number>-security.json` when the
  effective evidence contract requires a security review. The trusted plan
  maps the two identifiers. A session cannot select another leaf.
- Chapter 7 may write `.md` pages under `backend/docs/`, `frontend/docs/`
  and `packages/<name>/docs/` only for components identified by the leaf's
  unique Parallel ownership row. A package requires an explicit package name.
  Root `mkdocs.yml` and `CHANGELOG.md` remain outside this grant. Existing
  protected-path, review and evidence requirements still apply.

The publisher step of planning is not a session profile. The runner performs
publication from the shaped plan.

### Post-session checks

- The runner compares the session's changes with the candidate before the
  session. A change outside the profile's write scope stops the chapter with a
  blocked verdict that names each path.
- A change to a protected path stops the chapter unless the leaf plan
  declares the `infrastructure` factor and the owner approved that plan. A
  factor derived from the changed paths never lifts the block. With the
  declared factor, the leaf keeps human acceptance.
- The post-session checks add at most 2 minutes to a chapter (QE-8).
- A reviewer session that changes the anchored tree invalidates its own
  review.
- Chapter 6 and Chapter 8 never reuse a cached check result from
  `run_check.py`, as today. A check result reused in Chapter 5 must name the
  candidate tree it ran on.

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
- The gate record holds the SHA-256 of the approved artifact, or the commit
  SHA of the gated change. A later change of the artifact or the commit makes
  the record stale.
- The automation runs under a GitHub App or a dedicated bot account, never
  under the owner's login. That identity is not in `ELIMS_GATE_OWNERS`, so the
  owner can review and approve a pull request that the automation opened.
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
  `ELIMS_AUTHENTICATED_GATES`, `ELIMS_GATE_OWNERS`, `ELIMS_DURABLE_RESUME`.

## Permissions and access control

- The model session runs in a job that has no reference to the automation
  credential. The credential is not in the job's environment, files, or
  process memory. `GH_TOKEN` in the session is the job's `GITHUB_TOKEN` with
  read permissions only, and checkout keeps no credential.
- A second job holds the automation credential. It runs code from the base
  SHA or `main`, and it never runs candidate code. It validates and applies
  the plan or the artifacts that the session job uploaded. It performs every
  push, pull request, label, comment, and Project change.
- Owner-approved clarification of D-2 and AC-3 (SFV2-022). For
  `elims-merge` targeting `main`, load runner code and policy at the exact
  `github.event.pull_request.base.sha`. For a valid integration target,
  load them from `refs/heads/main`. Pass the integration base SHA only as
  `--base-sha` to `integration-merge`. Reject any other target before
  minting an automation token.
- The automation credential has no `workflow` scope, and the scope stays
  absent. The planned credential is a GitHub App installation token or a bot
  account token. The owner creates the App.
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

- The repository is public, so anyone can download an uploaded artifact.
  The runner redacts known secret values and token patterns (`ghp_`,
  `github_pat_`, `sk-ant-`) from every output before it leaves the runner:
  logs, comments, the manifest and the manifest ref, receipts, and uploaded
  artifacts. This redaction has the highest priority of the security work.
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
- Each flag off restores current behavior, and each package reverts in one
  merge.
- The default `ELIMS_MAX_PARALLEL` stays 1.

## Acceptance criteria

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC-1 | PR-1 | A delivery run | A session reads its environment, git configuration, `/proc/<pid>/environ` of every process of its job, and the job's files | No automation credential is present anywhere in the session job, because the credential exists only in the second job |
| AC-2 | PR-1 | A session with `GH_TOKEN` | It tries a label, push, or Project write | GitHub refuses it |
| AC-3 | PR-2 | A leaf branch that changes `flow.py` | `elims-merge` runs | For a target of `main`, the job runs `flow.py` at the exact event base SHA. For an integration target, it runs `flow.py` from `refs/heads/main` and passes the integration base SHA only as data |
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
| AC-21 | PR-8 | A leaf PR whose merge into the integration branch fails | `elims-merge` ends | The leaf has a classed note and Blocked status |
| AC-22 | PR-8 | A Chapter 6 run with the electronics factor | The verifiers run | The electronics verifier runs once, started by the orchestrator |
| AC-23 | PR-11 | A finished run | The record is read | Each agent has parent, skill, model, start, end, status, and evidence hashes |
| AC-24 | PR-11 | The weekly report | It runs | It shows critical path, time per chapter, correction loops, interventions |
| AC-25 | PR-12 | The regression catalogue | CI runs it | Each gate, permission, and recovery rule has a case, and no case calls a model |
| AC-26 | PR-13 | A model or effort change | It is proposed | It cites recorded cost and quality data |
| AC-27 | QE-8 | A chapter with a typical diff | The post-session checks run | They take at most 2 minutes (measured, recorded in the run manifest) |
| AC-28 | QE-4 | Each flag off | The regression suite runs | Behavior equals the behavior before the change |
| AC-29 | QE-4 | A work package merged without a flag | It is reverted in one merge | The suite passes and the earlier behavior returns |
| AC-30 | PR-3 | The automation identity opens a pull request | It, or a label it applied, claims an approval | The gate stays invalid; only a login in `ELIMS_GATE_OWNERS` approves, and the record names the commit or SHA-256 |
| AC-31 | PR-4 | A leaf that touches `.claude/**` without a declared `infrastructure` factor | A Chapter 5 session changes a protected path | The chapter stops blocked, although the derived factor is `infrastructure` |
| AC-32 | PR-6 | A PAT value in the manifest, a receipt, or an artifact to upload | The runner writes the manifest ref, the receipt, or the upload | The value is replaced with `[REDACTED]` in each output |
| AC-33 | PR-9 | A resumed chapter whose manifest records a done mutation | The resume runs | It repeats no mutation, and the attempt number is unchanged; `flow.py retry` adds one |
| AC-34 | PR-10 | An orchestrator in a real session | It calls a skill with `disable-model-invocation: true` | The runtime check records whether the call is blocked, and the result is stored as evidence |
| AC-35 | QE-2 | The permission-violation, gate-bypass, prompt-injection, and stale-evidence cases | The regression catalogue runs | Every case blocks (100%) |

## Verification plan

### Minimum evidence contract

| Evidence | Required | Specification rationale | Acceptance criteria |
| --- | --- | --- | --- |
| Focused tests | yes | Each rule has unit tests first | AC-4 to AC-11, AC-14 to AC-20, AC-23 to AC-25, AC-30 to AC-33, AC-35 |
| Regression tests | yes | Plugin suite and deterministic evals | All |
| System validation | yes | Dry runs of runners and a test repository run | AC-1, AC-3, AC-12, AC-16, AC-17, AC-22, AC-34 |
| Browser validation | no | No user interface | None |
| Security review | yes | Credentials and gates | AC-1 to AC-11, AC-30 to AC-32 |
| Migration validation | no | No schema | None |
| Rollback validation | yes | Flag on, flag off, and revert | AC-4, AC-17, AC-28, AC-29 |
| Performance validation | yes | QE-8 limits check time (strengthens the contract) | AC-27 |
| Operational validation | yes | Workflows on GitHub | AC-2, AC-3, AC-13, AC-21 |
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
| AC-3, AC-21 | Operational | GitHub Actions on test leaves targeting main and integration | Workflow logs showing checkout revisions and merge arguments |
| AC-4 to AC-20, AC-23 to AC-25, AC-30 to AC-33, AC-35 | Focused tests | pytest | Test report |
| AC-27 | Performance | pytest timing and a workflow run | Manifest timing record |
| AC-28, AC-29 | Rollback | Flag-off test run; revert on a test branch | Test report |
| AC-34 | System | Real session run | Session log |
| AC-22 | System | Chapter 6 dry run | Session log |
| AC-26 | Review | Pull request of the change | Cited data |

## Architecture questions

Answered in ADR-003: where trusted code comes from, how the credential is
split, how gates are authenticated, and how the runner is decomposed.

## Dependencies

- PR #135 (token optimization Part B, merged): `usage_metrics.py`,
  `run_check.py`, `review_context.py`, `delegate.py`, and `benchmark.py`. This
  specification extends them and does not replace them.
- PR #134 (optional external token tools, merged): `external_tools.py`, the
  `rtk_rewrite.py` hook, the Context Mode MCP server, and
  `.claude/local-session.settings.json`. These are protected paths, and the
  MCP allowlist covers the Context Mode tools.

## Assumption lifecycle

| State | Claim | Owner | Verification or mitigation | Resolution gate or reassessment | Consequence if false |
| --- | --- | --- | --- | --- | --- |
| Open [UNVERIFIED] | The PAT has no `workflow` scope; the owner has not verified it. Assume absent and keep it absent | Fabien Meyer | Check the token settings | Before Wave A acceptance | Agents could change workflows |
| Verified 2026-12-16 | `main` has ruleset 27844155: no deletion, no force-push, a pull request with 0 approvals and code-owner review. There is no CODEOWNERS file and no required status check | Fabien Meyer | Owner statement | Wave A system validation | Code-owner review cannot take effect and checks do not gate merges |
| Verified 2026-12-16 | `integration/*` has no protection and no ruleset | Fabien Meyer | Owner statement | Wave A system validation | A force-push or deletion of an integration branch is possible |
| Open [UNVERIFIED] | `disable-model-invocation: true` blocks a model call to that skill at runtime | Agent | Runtime check (AC-34) | Wave C system validation | An orchestrator could call a skill that must stay human-only |
| Open | A read-only `GITHUB_TOKEN` gives sessions the reads they need | Agent | Stub session test | Wave A system validation | Sessions need a narrower read token |
| Open | Skill `model:` overrides `--model` | Agent | Runtime check | Wave B | Metrics record the wrong model |

## Open questions

- None. The owner answered the credential split on 2026-12-16 (Decisions D-2 to D-5).

## Decisions

```text
[HUMAN-DECISION] D-1: Where to store the durable manifest?
- Options: `refs/elims/runs/<issue>`; download the previous artifact; commit on the leaf branch
- Choice: a dedicated ref, with redaction of the manifest and the receipts
- Decided by: Fabien Meyer, 2026-12-16
- Reason: survives artifact expiry and stays out of the leaf diff and anchor
- Reversal: move the reader to another store
```

```text
[HUMAN-DECISION] D-2: How is the credential split enforced?
- Options: a second job with the credential applies the session's output; the same job with a changed environment
- Choice: a second job. The session job has no credential. The second job runs trusted code (see AC-3 for merge targets)
- Decided by: Fabien Meyer, 2026-12-16
- Reason: one job and one user cannot hide a credential from a session (`/proc`)
- Reversal: medium; workflow and runner change
```

```text
[HUMAN-DECISION] D-3: Which identity runs the automation and authenticates gates?
- Options: a GitHub App or a bot account now; the maintainer's PAT now and an App later
- Choice: an App or a bot account now; the owner creates it
- Decided by: Fabien Meyer, 2026-12-16
- Reason: the owner's login must differ from the automation's login
- Reversal: medium
```

```text
[HUMAN-DECISION] D-4: What lifts the protected-path block?
- Choice: only the declared and owner-approved `infrastructure` factor; a derived factor never does
- Decided by: Fabien Meyer, 2026-12-16
```

```text
[HUMAN-DECISION] D-5: What does a resume do with the attempt?
- Choice: a resume reuses the attempt; only an explicit retry adds one
- Decided by: Fabien Meyer, 2026-12-16
```

## Approval

Pending human definition approval.

## Implementation evidence
