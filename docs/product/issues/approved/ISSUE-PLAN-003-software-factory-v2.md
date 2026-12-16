---
id: ISSUE-PLAN-003
title: Software factory v2 harness hardening
status: approved
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-16
approved_by: ELIMS autopilot
approved_at: 2026-12-16
approval_basis: "definition approval of SPEC-003 by Fabien Meyer on 2026-12-16"
delivery_mode: feature
related_prd: PRD-003
related_specifications: [SPEC-003]
related_decisions: [ADR-003]
product_review: pass
issue_review: pass
github_repository: FabienMeyer/elims
github_publication: published
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
planned_labels: [rdy-to-implement]
related_change_brief: docs/product/changes/CHANGE-003/brief.md
policy_version: 1.8.0
workflow_profile: critical
---

## Delivery outcome

The ELIMS software factory runs its delivery, planning, and feature sessions
without a credential that can change GitHub state. Its human gates need an
authenticated action of the owner. A session cannot change the files that judge
it. Every run records its runtime and can resume without repeating a mutation.
Delivery stays sequential, and the plan adds no paid evaluation runs.

The package is PRD-003, SPEC-003, and ADR-003. The owner approved it twice:
first with the commit `9953ac8`, then again after the revisions of the owner's
planning answers (commit `a03ac5c`). The plan covers the four waves of the PRD
(A security, B reliability, C skills, D evidence). The plan follows the
rollout order of the PRD: Wave A and Wave C first, then Wave B and Wave D.

Identifiers start at ISSUE-301. ISSUE-PLAN-001 uses ISSUE-000 to ISSUE-012, and
ISSUE-PLAN-002 uses ISSUE-201 to ISSUE-209.

### Product-review basis

The product-review report (`docs/product/changes/CHANGE-003/product-review.md`)
records two required findings in its second review: R1 (the trusted-code rule
covers only `elims-merge`) and R2 (the Actions cache crosses the job
boundary). The owner answered both on 2026-12-16T18:03Z and said: do not amend
SPEC-003 or ADR-003; add both as acceptance criteria on the Wave A leaf; they
tighten the approved credential split and change no approved behavior. This
plan records them as OC-1 and OC-2 on ISSUE-302. The review report carries a
resolution section for them. On that basis `product_review` is `pass`. The
planning runner did not run a new product review, because the owner answers
leave the reviewed text unchanged.

### Owner criteria

| Criterion | Text (owner, 2026-12-16T18:03Z) | Leaf |
| --- | --- | --- |
| OC-1 | Every job that references the automation credential checks out the base SHA or `main` and runs no candidate file. A workflow-lint regression case enforces it over every listed workflow and the trusted delivery job. | ISSUE-302 (the trusted delivery job: ISSUE-304) |
| OC-2 | Credential-holding jobs set `enable-cache: false`, the session job saves no cache, and a lint case fails any credential-holding job that has a cache step. | ISSUE-302 (the session and trusted jobs: ISSUE-304) |

## Main tracking issue

### Title

`[tracking] Software factory v2 harness hardening`

### Body

- **Type:** `tracking`
- **Stable identifier:** ISSUE-PLAN-003
- **Outcome:** the ELIMS software factory runs sessions without a credential that can change GitHub state, accepts only authenticated owner gates, blocks session changes to protected files, and resumes without repeating a mutation. This issue contains no implementation work.
- **Sources:** PRD-003 (`docs/product/requirements/approved/PRD-003-software-factory-v2.md`), SPEC-003 (`docs/specifications/approved/SPEC-003-software-factory-v2.md`), ADR-003 (`docs/decisions/accepted/ADR-003-trusted-runner-and-credential-split.md`), change brief (`docs/product/changes/CHANGE-003/brief.md`)
- **Children:** ISSUE-301 to ISSUE-326.
- **Planned labels:** `type:tracking`, `area:repository`, `area:ci`, `area:infrastructure`, `area:documentation`
- **Owner steps (no agent action):**
  - [ ] 1. Before ISSUE-307 starts, create the GitHub App (or a dedicated bot account) and install it on the repository. Check that it reaches the user-owned Project. Store its credentials as repository secrets. Keep the classic PAT until the identity is validated. Then remove the PAT secret.
  - [ ] 2. Deliver ISSUE-302, ISSUE-304, ISSUE-305, ISSUE-307, ISSUE-312, and ISSUE-322 from a local computer. They change `.github/workflows/`, and the automation credential has no `workflow` scope. Keep it absent. An automatic delivery of these leaves stops at the push and holds the delivery slot until the owner acts.
  - [ ] 3. Before Wave A acceptance, check the token settings of the PAT: it has no `workflow` scope (`[UNVERIFIED]` today).
  - [ ] 4. Before Wave A system validation, add a ruleset for `integration/*` that blocks deletion and force-push. `main` has ruleset 27844155 (verified 2026-12-16); it has no CODEOWNERS file and no required checks.
  - [ ] 5. After Wave A acceptance, set `ELIMS_GATE_OWNERS` and decide when to set `ELIMS_AUTHENTICATED_GATES=1`. Set `ELIMS_DURABLE_RESUME` after Wave B validation.
  - [ ] 6. Recommended: do not merge unrelated changes of `.claude/` or `.github/workflows/` into the integration branch between ISSUE-302 and ISSUE-326.
- **Closes** when all children close as completed.

## Issue hierarchy

```text
ISSUE-PLAN-003 [tracking] Software factory v2 harness hardening
|-- ISSUE-301 [repository] Redact secrets from every runner output
|-- ISSUE-302 [ci] Run every credential-holding workflow from trusted code and without a shared cache
|-- ISSUE-303 [repository] Decompose the runner into session, checks, publication, and checkpoint modules
|-- ISSUE-304 [ci] Run each chapter's model session in a job without the automation credential
|-- ISSUE-305 [ci] Apply the job split to the planning and feature workflows
|-- ISSUE-306 [repository] Make gate records valid only with an authenticated owner action
|-- ISSUE-307 [ci] Run the automation under a GitHub App or bot identity that cannot approve
|-- ISSUE-308 [repository] Stop a chapter that changes a file outside its write scope or a protected path
|-- ISSUE-309 [repository] Derive risk from the changed paths and keep the stricter factor
|-- ISSUE-310 [repository] Act on notes and planning answers only from authorized logins
|-- ISSUE-311 [repository] Allow only exact MCP tools, harden the shell guard, and pin kicad-happy
|-- ISSUE-312 [repository] Pin the Claude Code version and record the run identity
|-- ISSUE-313 [repository] Classify every session outcome from structured fields
|-- ISSUE-314 [repository] Show a classified reason and Blocked status on every harness failure
|-- ISSUE-315 [repository] Resume an interrupted delivery from a durable manifest ref
|-- ISSUE-316 [repository] Resume without repeating a mutation; add an attempt only on retry
|-- ISSUE-317 [repository] Validate every skill, command, and agent definition with negative tests
|-- ISSUE-318 [repository] Fix skill defects: run the electronics verifier once and add /factory-status
|-- ISSUE-319 [repository] Check at runtime whether a skill that refuses model invocation is blocked
|-- ISSUE-320 [repository] Record per-agent timing, parents, and evidence hashes in the run record
|-- ISSUE-321 [repository] Show the critical path, chapter times, correction loops, and interventions
|-- ISSUE-322 [ci] Show a classed note and Blocked status when a merge into the integration branch fails
|-- ISSUE-323 [repository] Add the deterministic regression catalogue for gates, permissions, and recovery
|-- ISSUE-324 [repository] Prove rollback with each flag off and with a package reverted
|-- ISSUE-325 [docs] Require recorded cost and quality data for a model or effort change
`-- ISSUE-326 [docs] Document the hardened factory for the owner and the maintainer
```

The hierarchy has one level. No child tracking issue is necessary.

## Acceptance-criteria traceability

The primary leaf completes the criterion. A supporting leaf delivers a part of
it or enables it. OC-1 and OC-2 are the owner criteria above.

| Acceptance criterion | Primary leaf issue | Supporting issues | Coverage |
| --- | --- | --- | --- |
| AC-1 | ISSUE-304 | ISSUE-303, ISSUE-305 | Covered |
| AC-2 | ISSUE-304 | ISSUE-303, ISSUE-305 | Covered |
| AC-3 | ISSUE-302 | ISSUE-303, ISSUE-304 | Covered |
| AC-4 | ISSUE-306 | None | Covered |
| AC-5 | ISSUE-306 | None | Covered |
| AC-6 | ISSUE-308 | ISSUE-303 | Covered |
| AC-7 | ISSUE-308 | None | Covered |
| AC-8 | ISSUE-309 | None | Covered |
| AC-9 | ISSUE-310 | None | Covered |
| AC-10 | ISSUE-301 | None | Covered |
| AC-11 | ISSUE-311 | None | Covered |
| AC-12 | ISSUE-312 | None | Covered |
| AC-13 | ISSUE-312 | None | Covered |
| AC-14 | ISSUE-313 | ISSUE-303 | Covered |
| AC-15 | ISSUE-313 | ISSUE-303 | Covered |
| AC-16 | ISSUE-314 | ISSUE-303 | Covered |
| AC-17 | ISSUE-315 | ISSUE-303 | Covered |
| AC-18 | ISSUE-316 | ISSUE-303 | Covered |
| AC-19 | ISSUE-317 | None | Covered |
| AC-20 | ISSUE-317 | None | Covered |
| AC-21 | ISSUE-322 | None | Covered |
| AC-22 | ISSUE-318 | None | Covered |
| AC-23 | ISSUE-320 | None | Covered |
| AC-24 | ISSUE-321 | None | Covered |
| AC-25 | ISSUE-323 | None | Covered |
| AC-26 | ISSUE-325 | None | Covered |
| AC-27 | ISSUE-308 | None | Covered |
| AC-28 | ISSUE-324 | None | Covered |
| AC-29 | ISSUE-324 | None | Covered |
| AC-30 | ISSUE-307 | ISSUE-306 | Covered |
| AC-31 | ISSUE-308 | None | Covered |
| AC-32 | ISSUE-301 | None | Covered |
| AC-33 | ISSUE-316 | None | Covered |
| AC-34 | ISSUE-319 | None | Covered |
| AC-35 | ISSUE-323 | None | Covered |
| OC-1 | ISSUE-302 | ISSUE-304, ISSUE-305 | Covered |
| OC-2 | ISSUE-302 | ISSUE-304, ISSUE-305 | Covered |

All 35 acceptance criteria of SPEC-003 and both owner criteria have one primary leaf.
ISSUE-303, ISSUE-326 have no primary criterion (see Uncovered or duplicate scope).

### Evidence-contract coverage

| Evidence | Primary leaves |
| --- | --- |
| Focused tests | Every code leaf (strict TDD) |
| Regression tests | ISSUE-303, ISSUE-323; every leaf runs the plugin suite |
| System validation | ISSUE-301, ISSUE-304, ISSUE-305, ISSUE-307, ISSUE-312, ISSUE-315, ISSUE-318, ISSUE-319 |
| Security review | ISSUE-301 to ISSUE-311 |
| Rollback validation | ISSUE-306, ISSUE-324 |
| Performance validation | ISSUE-308 (AC-27) |
| Operational validation | ISSUE-302, ISSUE-312, ISSUE-322 |
| Documentation review | Every leaf for its pages; ISSUE-326 for the whole |
| Human acceptance | The feature pull request (feature mode), once |
| Not required | Browser, migration, and hardware validation (no user interface, no schema) |

## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-301 | None | First leaf. The owner made redaction the most urgent task. |
| ISSUE-302 | ISSUE-301 | Orders the first owner-local leaf after an automatic leaf, so the first label wave does not stall on an owner step. |
| ISSUE-303 | ISSUE-301 | The module split reuses the redaction module and must not run beside another edit of the runner scripts. |
| ISSUE-304 | ISSUE-302, ISSUE-303 | Needs the lint of the first dependency and the modules of the second. |
| ISSUE-305 | ISSUE-304 | Applies the pattern of its dependency to two more workflows. |
| ISSUE-306 | ISSUE-303 | Uses the chapter-gates and publication modules. |
| ISSUE-307 | ISSUE-304, ISSUE-305, ISSUE-306 | Needs the job split of both workflows and the gate rule that the identity must not satisfy. |
| ISSUE-308 | ISSUE-303, ISSUE-304 | Uses the chapter-gates module and shares `afk_delivery.py` with the job split. |
| ISSUE-309 | ISSUE-308 | Shares `workflow_policy.py` with its dependency. |
| ISSUE-310 | ISSUE-305, ISSUE-306 | Shares `flow.py` with the gate leaf and `afk_planning.py` with the planning split. |
| ISSUE-311 | ISSUE-308 | Follows the post-session checks so that the guards stay defense in depth behind them. |
| ISSUE-312 | ISSUE-307 | Shares three workflow files with the identity leaf. |
| ISSUE-313 | ISSUE-303, ISSUE-308 | Uses the session module and shares `afk_delivery.py` with the post-session checks. |
| ISSUE-314 | ISSUE-310, ISSUE-312, ISSUE-313 | Uses the classified states; shares `flow.py` with the authorized-notes leaf and the delivery code with the identity leaf. |
| ISSUE-315 | ISSUE-301, ISSUE-312, ISSUE-314 | Stores redacted manifests; shares `run_manifest.py` and the stop path with its dependencies. |
| ISSUE-316 | ISSUE-310, ISSUE-315 | Needs the manifest store; shares `flow.py` with the authorized-notes leaf. |
| ISSUE-317 | None | Independent of Wave A. Wave C goes first with Wave A. |
| ISSUE-318 | ISSUE-317 | Fixes the defects that the audit reports. |
| ISSUE-319 | ISSUE-317 | Uses the audit rule as the fallback guard. |
| ISSUE-320 | ISSUE-312, ISSUE-316 | Needs the run identity and the attempt rule that share `run_manifest.py`. |
| ISSUE-321 | ISSUE-320 | Reads the record of its dependency. |
| ISSUE-322 | ISSUE-307, ISSUE-316 | Shares `elims-merge.yml` with the trusted-code and identity leaves, and `flow.py` with the attempt leaf. |
| ISSUE-323 | ISSUE-309, ISSUE-311, ISSUE-322 | A case for each rule needs the rules to exist; shares one docs page with ISSUE-325. |
| ISSUE-324 | ISSUE-306, ISSUE-315, ISSUE-323 | The drill needs both flags and the catalogue. |
| ISSUE-325 | ISSUE-323 | Shares one page with the catalogue leaf. |
| ISSUE-326 | ISSUE-311, ISSUE-318, ISSUE-319, ISSUE-321, ISSUE-324, ISSUE-325 | Runs last: it describes every earlier leaf and edits pages that they also edit. |

The order has these chains:

- Wave A: ISSUE-301, ISSUE-302 or ISSUE-303, then ISSUE-304 and ISSUE-305, then ISSUE-307; ISSUE-306 and ISSUE-310; ISSUE-308, ISSUE-309, ISSUE-311.
- Wave C: ISSUE-317, then ISSUE-318 and ISSUE-319.
- Wave B and Wave D follow, ending in ISSUE-326.

There is no cycle. The first wave is ISSUE-301 and ISSUE-317.

The human approval of the definition authorizes this plan and every label wave.
In planning-runner mode, the label-wave workflow adds `rdy-to-implement` after
the published plan reaches `main`. When all dependencies of a later leaf close
as completed, the label-wave workflow adds `rdy-to-implement` to it without a
further approval. `ELIMS_MAX_PARALLEL` stays 1.

## Parallel ownership

| Issue | Exclusive resources or boundaries | Rationale |
| --- | --- | --- |
| ISSUE-301 | .claude/skills/sw-factory/skills/shared/scripts/redact.py, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/session_stream.py, .claude/skills/sw-factory/skills/shared/tests/test_redact.py | The runner output paths. The repository is public, so the owner made redaction the most urgent security task. |
| ISSUE-302 | .github/workflows/elims-status.yml, .github/workflows/elims-merge.yml, .github/workflows/elims-learn.yml, .github/workflows/elims-report.yml, .github/workflows/elims-main-guard.yml, .github/workflows/elims-label-waves.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .github/workflows/elims-delivery.yml, .claude/skills/sw-factory/skills/shared/tests/test_workflow_lint.py | All credential-holding workflow files. No other Wave A workflow leaf may share a wave with it. |
| ISSUE-303 | .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py, .claude/skills/sw-factory/skills/shared/scripts/afk_feature.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py, .claude/skills/sw-factory/skills/shared/scripts/runner_gates.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py, .claude/skills/sw-factory/skills/shared/scripts/runner_checkpoint.py | It rewrites the three runner scripts, so no other leaf changes them at the same time. |
| ISSUE-304 | .github/workflows/elims-delivery.yml, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py | The delivery workflow and the handoff between its two jobs. |
| ISSUE-305 | .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py, .claude/skills/sw-factory/skills/shared/scripts/afk_feature.py | The planning and feature workflow files and their runners. |
| ISSUE-306 | .claude/skills/sw-factory/skills/shared/scripts/flow.py, .claude/skills/sw-factory/skills/shared/scripts/status.py, .claude/skills/sw-factory/skills/shared/scripts/merge_readiness.py | The gate code of `flow.py`. |
| ISSUE-307 | .github/workflows/elims-delivery.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .github/workflows/elims-label-waves.yml, .github/workflows/elims-merge.yml, docs/operations/authentication.md | The token step of every trusted job. |
| ISSUE-308 | .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_gates.py, .claude/skills/sw-factory/skills/shared/scripts/review_anchor.py, .claude/skills/sw-factory/skills/shared/workflow_policy.py | The protected-path list and the post-session checks. |
| ISSUE-309 | .claude/skills/sw-factory/skills/shared/workflow_policy.py, .claude/skills/sw-factory/skills/shared/scripts/assess_change.py | Policy tables and their tests. |
| ISSUE-310 | .claude/skills/sw-factory/skills/shared/scripts/flow.py, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py | The two readers. |
| ISSUE-311 | .claude/skills/sw-factory/skills/shared/hooks/guard_mcp.py, .claude/skills/sw-factory/skills/shared/hooks/guard_gated_mutations.py, .claude/settings.json | The two guards and the plugin pin. |
| ISSUE-312 | .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/usage_metrics.py, .github/workflows/elims-delivery.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml | The manifest and the install steps of three workflows. |
| ISSUE-313 | .claude/skills/sw-factory/skills/shared/scripts/session_stream.py, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py | The classification code. |
| ISSUE-314 | .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py, .claude/skills/sw-factory/skills/shared/scripts/flow.py | The stop path of the publication module. |
| ISSUE-315 | .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/runner_checkpoint.py | The manifest store. |
| ISSUE-316 | .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/flow.py | The attempt logic. |
| ISSUE-317 | .claude/skills/sw-factory/skills/shared/scripts/audit_skills.py, .claude/skills/sw-factory/skills/shared/tests/test_audit_skills.py | The audit script and its tests. |
| ISSUE-318 | .claude/skills/sw-factory/skills/06-verification-and-validation-orchestrator, .claude/skills/sw-factory/skills/06-verification-and-validation-technical-verifier, .claude/skills/sw-factory/commands | The Chapter 6 skill files and the commands. |
| ISSUE-319 | .claude/skills/sw-factory/skills/shared/scripts/audit_skills.py, .claude/skills/sw-factory/skills/shared/scripts/skill_runtime_check.py | The runtime check. |
| ISSUE-320 | .claude/skills/sw-factory/skills/shared/scripts/usage_metrics.py, .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py | The metric schema. |
| ISSUE-321 | .claude/skills/sw-factory/skills/shared/scripts/factory_report.py, .claude/skills/sw-factory/skills/shared/tests/test_factory_report.py | The report script. |
| ISSUE-322 | .github/workflows/elims-merge.yml, .claude/skills/sw-factory/skills/shared/scripts/flow.py | The merge workflow. |
| ISSUE-323 | .claude/evals, .claude/skills/sw-factory/skills/shared/scripts/workflow_evals.py, docs/operations/factory-optimization.md | The eval catalogue and its page. |
| ISSUE-324 | .claude/skills/sw-factory/skills/shared/tests/test_rollback.py | Tests and a record only. |
| ISSUE-325 | docs/operations/factory-optimization.md | One page. It is also an exclusive resource of ISSUE-323. |
| ISSUE-326 | docs/operations/afk-implementation.md, docs/operations/authentication.md, docs/operations/workflow-reference.md, docs/operations/observability.md | The operations pages. Earlier leaves edit parts of them, so this leaf runs last. |

Resources are comma-separated repository-relative paths. New files carry their planned path. Leaves that share a resource are ordered by a dependency, so no two of them run
in the same wave. The operations pages that many leaves touch for documentation are reconciled by ISSUE-326. ISSUE-PLAN-001 and ISSUE-PLAN-002 do not touch these paths.
The label-wave workflow does not compare two plans.

## Agent decisions

```text
[AGENT-DECISION] D-1: Which basis gives `product_review: pass`?
- Options: run a new product review; record the owner's resolution of R1 and R2 as plan criteria
- Choice: record the resolution (OC-1, OC-2) and add a resolution section to the review report
- Reason: the owner decided on 2026-12-16T18:03Z that no amendment and no new approval round are needed; a new review of unchanged text would return the same two findings
- Reversal: run /product-reviewer again; low cost
```

```text
[AGENT-DECISION] D-2: Which delivery mode?
- Options: feature; leaf
- Choice: feature
- Reason: the default; one acceptance of the complete feature. Runner changes on the integration branch do not affect the running factory before the owner accepts and merges them
- Reversal: change `delivery_mode` before publication
```

```text
[AGENT-DECISION] D-3: Where do OC-1 and OC-2 sit?
- Options: one Wave A leaf; every Wave A leaf
- Choice: ISSUE-302, the first Wave A workflow leaf; ISSUE-304 and ISSUE-305 must pass the same lint for their new jobs
- Reason: the owner asked for the Wave A leaf; the lint is one test over all workflows
- Reversal: move the criteria to another leaf
```

```text
[AGENT-DECISION] D-4: How are leaves that edit `.github/workflows/` delivered?
- Options: add the `workflow` scope to the credential; the owner delivers them locally; split every workflow edit into its own owner task
- Choice: the owner delivers ISSUE-302, 304, 305, 307, 312, and 322 locally (owner step 2), as for ISSUE-PLAN-002
- Reason: the owner said to assume the scope is absent and keep it absent; SPEC-003 forbids the scope
- Reversal: none needed; a leaf that no longer edits a workflow becomes automatic
```

```text
[AGENT-DECISION] D-5: What factors and profile does each leaf get?
- Options: the package factors for every leaf; only the factors that the leaf scope touches
- Choice: scope factors. Leaves that change `.claude/**` or `.github/**` carry `infrastructure` (derived rule of SPEC-003 Risk) and get the `critical` profile. ISSUE-325 and ISSUE-326 edit documentation only and get `trivial` with `documentation-only`
- Reason: the rule of the issue shaper; the package profile `critical` still governs the feature acceptance
- Reversal: change the factors and labels before publication
```

```text
[AGENT-DECISION] D-6: How are the optional findings of the product review used?
- Options: new leaves; deferred-work candidates; inside an existing leaf
- Choice: inside a leaf where a leaf already owns the code (the security-factor path list in ISSUE-309, the `/factory-status` and AC-22 trace in ISSUE-318, the kicad-happy pin in ISSUE-311, a cancelled note in ISSUE-314); the others stay deferred (section Deferred work)
- Reason: review-convergence rule: optional findings never start another loop
- Reversal: open a follow-up issue
```

```text
[AGENT-DECISION] D-7: Is the single real session of ISSUE-319 allowed?
- Options: a real session run once; no runtime check
- Choice: one real run, once, as evidence for AC-34
- Reason: the owner asked for a runtime check (Q6); PRD-003 excludes paid evaluation suites, not a single check
- Reversal: remove the leaf; the audit rule of ISSUE-317 stays
```

```text
[AGENT-DECISION] D-8: Which leaf holds each unresolved assumption?
- Options: the first leaf that touches it; the last leaf of the wave
- Choice: the leaf that owns the verification evidence (table Assumption and risk ownership)
- Reason: assumption-lifecycle rule
- Reversal: reassign before publication
```

## Uncovered or duplicate scope

- Every acceptance criterion has one primary leaf. There is no duplicate.
- ISSUE-303 (runner decomposition, ADR-003 decision 7) and ISSUE-326 (documentation) have no primary acceptance criterion. ISSUE-303 is a behavior-preserving enabler that the unchanged plugin suite verifies (QE-1). ISSUE-326 documents the whole change.
- QE-3 (the harness from the base commit validates each candidate harness change) is met by ISSUE-302 and ISSUE-304 together.
- QE-5 (sequential delivery) holds because no leaf changes `ELIMS_MAX_PARALLEL` (ISSUE-322 states it).
- QE-6 (no added token use) holds because no leaf adds a model call. ISSUE-319 makes one real call once (D-7).
- QE-7 (command compatibility) is met by ISSUE-318.

## Deferred work

These optional or follow-up findings of the product review stay out of the plan
and are not new loops. They are recorded in
`docs/product/changes/CHANGE-003/product-review.md` as `elims-follow-up` blocks.

| Candidate | Why it is not in a leaf |
| --- | --- |
| Sync approval body text with the approved frontmatter | Documentation polish; the frontmatter records the gate |
| Limit analyst write scope over approved plans and briefs | Derived factors and authenticated gates limit the effect |
| Add `ghs_`, `gho_`, `ghu_`, `ghr_`, and PEM patterns to redaction | Known secret values are also redacted (ISSUE-301) |
| Refuse `ELIMS_AUTHENTICATED_GATES=1` while the automation login is a gate owner | The trusted job applies labels from a base-code table, so no gate label is applied today |
| Correct ADR-003 decision 3 and record the OAuth token as an accepted risk | Documentation of the existing exposure |
| Define the reference diff and timing boundary of AC-27 | ISSUE-308 records the reference diff and the interval in the manifest |
| Add a workflow `always()` step for a job timeout | ISSUE-314 covers the runner stop path and cancellation notes |
| Specify chapter chaining and the integration ruleset between jobs | Owner step 4 adds the ruleset; the runner mechanism is decided in ISSUE-304 |

## Open planning questions

None. The owner answered every planning question on 2026-12-16 (issue 139 and
the answers of 06:16Z and 18:03Z).

## Assumption and risk ownership

| Item | State | Owning leaf | Verification, mitigation, or reassessment | Required gate |
| --- | --- | --- | --- | --- |
| The PAT has no `workflow` scope | `[UNVERIFIED]` | ISSUE-307 | The owner checks the token settings (owner step 3); the scope stays absent | Before Wave A acceptance |
| `main` ruleset 27844155: no CODEOWNERS file, no required checks | Verified 2026-12-16 | ISSUE-307 | Record in Wave A system validation | Wave A system validation |
| `integration/*` has no ruleset | Verified 2026-12-16 | ISSUE-307 | The owner adds the ruleset (owner step 4); validation confirms it | Wave A system validation |
| A read-only `GITHUB_TOKEN` gives sessions the reads they need | `[UNVERIFIED]` | ISSUE-304 | Stub session test | Wave A system validation |
| The App reaches the user-owned Project | `[UNVERIFIED]` | ISSUE-307 | Check first; fall back to a bot account | Before Wave A system validation |
| `disable-model-invocation: true` blocks a model call at runtime | `[UNVERIFIED]` | ISSUE-319 | Runtime check (AC-34) | Wave C system validation |
| A skill `model:` overrides `--model` | `[UNVERIFIED]` | ISSUE-312 | Runtime check; the manifest records the actual model | Wave B |
| Risk: the redaction patterns miss a token form | Accepted in SPEC-003 | ISSUE-301 | Known-value redaction runs beside patterns | ISSUE-301 completion |

## Issue drafts

### ISSUE-301: [repository] Redact secrets from every runner output

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** Every output that leaves the runner (logs, comments, the run manifest, receipts, and files that a workflow uploads) has no secret value and no known token pattern.
- **PRD requirements:** PR-6
- **Specification acceptance criteria:** AC-10, AC-32 (primary).
- **Included scope:**
  - One redaction module in the shared scripts. It replaces known secret values and the patterns `ghp_`, `github_pat_`, and `sk-ant-` with `[REDACTED]`.
  - The runner applies it to logs, comments, the manifest, receipts, and every file that a workflow uploads, before the output leaves the runner.
  - A final scan of the upload directory that fails the chapter when a known secret value remains.
- **Excluded scope:**
  - The manifest ref (ISSUE-315) and the job split (ISSUE-304). Both reuse the module.
  - More token prefixes (follow-up block of the plan).
- **Dependencies:** None
- **ADR constraints:** ADR-003 decision 1 (redaction before upload); Security and operations
- **Completion criteria:**
  - [ ] AC-10 and AC-32 pass: a PAT value in a log line, a manifest, a receipt, and a file to upload becomes `[REDACTED]` in each output.
  - [ ] A value that is split over two stream chunks is still redacted.
  - [ ] Redaction is idempotent and leaves text without a secret unchanged.
  - [ ] The module makes no model call and no network call.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a dry run with a planted fake PAT; no output contains it. Security review: public artifacts.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/redact.py, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/session_stream.py, .claude/skills/sw-factory/skills/shared/tests/test_redact.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: one paragraph on redaction.
- **Migration and rollout impact:** None. Existing manifests stay readable.
- **Security and privacy impact:** This leaf is the redaction control. Known-value redaction and patterns both stay.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one module, one outcome.

### ISSUE-302: [ci] Run every credential-holding workflow from trusted code and without a shared cache

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** No job that references the automation credential runs a candidate file or restores a cache that an untrusted job can write.
- **PRD requirements:** PR-2, QE-3
- **Specification acceptance criteria:** AC-3, OC-1, OC-2 (primary).
- **Included scope:**
  - `elims-merge` runs `flow.py` from the base SHA (AC-3).
  - Every job of `elims-status`, `elims-merge`, `elims-learn`, `elims-report`, `elims-main-guard`, and `elims-label-waves` (the workflows that reference `ELIMS_AUTOMATION_TOKEN` and run no model session) checks out the base SHA or `main` and runs no candidate file.
  - `elims-delivery`, `elims-planning`, and `elims-feature` run a model session in the same job as the credential today. The lint lists them as pending entries of a known-gap list, with the reason. ISSUE-304 and ISSUE-305 remove their entries when the job split makes them pass OC-1 and OC-2.
  - Every such job sets `enable-cache: false` on `astral-sh/setup-uv` and has no cache step.
  - A workflow-lint regression test that lists the workflows and enforces both rules.
- **Excluded scope:**
  - The job split itself (ISSUE-304). That leaf adds its trusted job to the same lint cases.
  - The `workflow` scope of the credential (assumption row).
- **Dependencies:** ISSUE-301
- **ADR constraints:** ADR-003 decisions 1 and 3; owner answers Q1 and Q2 of 2026-12-16T18:03Z (no amendment of SPEC-003 or ADR-003)
- **Completion criteria:**
  - [ ] OC-1 (owner, 2026-12-16T18:03Z): the lint test fails any job that references the automation credential and does not check out the base SHA or `main`, or that runs a candidate file. It covers the six workflows above, and the known-gap list holds exactly the three session workflows.
  - [ ] OC-2 (owner, 2026-12-16T18:03Z): the lint test fails any credential-holding job that has a cache step or does not set `enable-cache: false`. The session job saves no cache.
  - [ ] AC-3 passes: a leaf branch that changes `flow.py` does not change the `flow.py` that `elims-merge` runs.
  - [ ] `elims-status` runs `status.py` from `main`, not from the merge commit of the pull request.
  - [ ] The lint test has one negative case for each rule. The six workflows pass it, and the three pending entries are the only exemptions.
  - [ ] The change adds no `workflow` scope and no new credential.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, deployment, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Operational validation: a test pull request that changes `flow.py` and `status.py`; the workflow logs show the base copies.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .github/workflows/elims-status.yml, .github/workflows/elims-merge.yml, .github/workflows/elims-learn.yml, .github/workflows/elims-report.yml, .github/workflows/elims-main-guard.yml, .github/workflows/elims-label-waves.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .github/workflows/elims-delivery.yml, .claude/skills/sw-factory/skills/shared/tests/test_workflow_lint.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:ci`, `area:infrastructure`, `risk:critical`, `workflow:critical`, `impact:security`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/workflow-reference.md`: the trusted-checkout and no-cache rules.
- **Migration and rollout impact:** No data migration. No flag gates this control, because the current state is the risk.
- **Security and privacy impact:** Closes the merge-decision takeover (PR-2) and the cache path from the session job to a credential-holding job.
- **Assumptions and accepted risks:** The `workflow` scope assumption is owned by ISSUE-307. The owner delivers this leaf from a local computer (owner step 2 of the main issue).
- **Size-gate result:** `pass`. One rule set, one lint test, one outcome. The workflow edits are mechanical and share the test.

### ISSUE-303: [repository] Decompose the runner into session, checks, publication, and checkpoint modules

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** The runner code separates session, pure checks, publication, and checkpoint, so that the trusted job loads no session code.
- **PRD requirements:** PR-1, PR-2, QE-1
- **Specification acceptance criteria:** None of its own (behavior-preserving) (primary). Supports: AC-1 to AC-3, AC-6, AC-14 to AC-18 (enables them).
- **Included scope:**
  - Split `afk_delivery.py` into a session module (command, run, stream parse, classification, output bundle), a chapter-gates module (pure evidence and path checks), a publication module (transition table), and a checkpoint module on top of `RunManifest`.
  - `afk_planning.py` and `afk_feature.py` import the same modules.
- **Excluded scope:**
  - Any change of behavior. New behavior arrives in later leaves.
  - Workflow files.
- **Dependencies:** ISSUE-301
- **ADR constraints:** ADR-003 decision 7 (runner decomposition)
- **Completion criteria:**
  - [ ] The plugin suite and the deterministic evals pass without a change of an assertion (QE-1).
  - [ ] The publication module imports no session module.
  - [ ] The chapter-gates module is pure: it makes no network call and no process call.
  - [ ] A characterization test shows that the transition table is unchanged.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Regression tests: the full plugin suite and `workflow_evals.py`. No other evidence type is new.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py, .claude/skills/sw-factory/skills/shared/scripts/afk_feature.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py, .claude/skills/sw-factory/skills/shared/scripts/runner_gates.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py, .claude/skills/sw-factory/skills/shared/scripts/runner_checkpoint.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:refactor`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the module map.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** No new capability. Smaller modules make the trust boundary reviewable.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One outcome (a behavior-preserving split). It has no criterion of its own and is verified by the unchanged suite.

### ISSUE-304: [ci] Run each chapter's model session in a job without the automation credential

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** A model session runs in a job that has no reference to the automation credential. A second job applies its output.
- **PRD requirements:** PR-1, QE-3
- **Specification acceptance criteria:** AC-1, AC-2 (primary). Supports: AC-3, OC-1, OC-2 (the lint covers the new job).
- **Included scope:**
  - The delivery workflow gets a session job and a trusted job. The session job has `CLAUDE_CODE_OAUTH_TOKEN` and a read-only `GITHUB_TOKEN`, checks out with `persist-credentials: false`, and uploads the candidate bundle, the redacted log, the receipts, and the outcome record.
  - The trusted job needs the session job, checks out the base SHA, validates the upload, and performs every push, pull request, label, comment, and Project change.
  - If the session job fails, the trusted job still runs to post the note and the Blocked status.
  - A stub session that dumps its environment, git configuration, every `/proc/<pid>/environ`, and its files is the test fixture.
- **Excluded scope:**
  - The planning and feature workflows (ISSUE-305).
  - The App identity (ISSUE-307).
- **Dependencies:** ISSUE-302, ISSUE-303
- **ADR constraints:** ADR-003 decisions 1, 3, 5; owner answer Q1 of 2026-12-16T06:16Z
- **Completion criteria:**
  - [ ] AC-1 passes: the stub session finds no automation credential in its environment, git configuration, `/proc/<pid>/environ` of every process of its job, or files.
  - [ ] AC-2 passes: with its `GH_TOKEN`, the stub session cannot label, push, or write to the Project; GitHub refuses each write.
  - [ ] The session job and the trusted job pass the lint cases of ISSUE-302 (OC-1, OC-2), and the `elims-delivery` entry leaves the known-gap list.
  - [ ] The session job saves no cache, and the trusted job restores none that the session job can write.
  - [ ] A failed session job still gives a leaf note and the Blocked status.
  - [ ] The session job reads the issue, code, and plan that it needs with the read-only token.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, deployment, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a workflow run with the stub session on a test leaf. Security review: credential exposure.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .github/workflows/elims-delivery.yml, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:ci`, `area:infrastructure`, `risk:critical`, `workflow:critical`, `impact:security`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md` and `docs/operations/workflow-reference.md`: the two-job flow and the artifact handoff.
- **Migration and rollout impact:** No flag, because the current state is the risk (ADR-003 Migration). The owner merges it when no delivery is in flight.
- **Security and privacy impact:** This is the credential boundary of PRD-003. The handoff could carry a secret: redaction (ISSUE-301) runs before upload and the trusted job scans again.
- **Assumptions and accepted risks:** `[UNVERIFIED]` A read-only `GITHUB_TOKEN` gives sessions the reads that they need. This leaf resolves it with the stub session test (gate: Wave A system validation).
- **Size-gate result:** `pass`. Two acceptance criteria, one boundary. The two jobs cannot be delivered apart: a session job alone stops every delivery.

### ISSUE-305: [ci] Apply the job split to the planning and feature workflows

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** The planning and feature sessions run without the automation credential, and a trusted job applies their output.
- **PRD requirements:** PR-1
- **Specification acceptance criteria:** None of its own (primary). Supports: AC-1, AC-2, OC-1, OC-2 (the same cases for two more workflows).
- **Included scope:**
  - `elims-planning` and `elims-feature` run their model session in a job without the automation credential and hand the plan or the artifacts to a trusted job.
  - The issue publisher step of planning runs only in the trusted job; the runner performs publication from the shaped plan.
- **Excluded scope:**
  - The delivery workflow (ISSUE-304).
  - The App identity (ISSUE-307).
- **Dependencies:** ISSUE-304
- **ADR constraints:** ADR-003 decisions 1 and 7 (planning and feature use the same split)
- **Completion criteria:**
  - [ ] The stub session test of ISSUE-304 passes for both workflows: no automation credential in the session job.
  - [ ] A planning run shapes the plan in the session job, and only the trusted job commits, pushes, and publishes it.
  - [ ] Both workflows pass the lint cases OC-1 and OC-2, and their entries leave the known-gap list.
  - [ ] A failed session job still gives the planning issue comment or the feature note.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, deployment, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a planning dry run and a feature dry run with a stub session.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py, .claude/skills/sw-factory/skills/shared/scripts/afk_feature.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:ci`, `area:infrastructure`, `risk:critical`, `workflow:critical`, `impact:security`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the planning and feature flows.
- **Migration and rollout impact:** As ISSUE-304.
- **Security and privacy impact:** Closes the same credential exposure in the planning and feature sessions.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One outcome, two workflows, the pattern of ISSUE-304.

### ISSUE-306: [repository] Make gate records valid only with an authenticated owner action

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** An approval or acceptance is valid only when GitHub shows an authenticated action of an owner login on the same content.
- **PRD requirements:** PR-3
- **Specification acceptance criteria:** AC-4, AC-5 (primary). Supports: AC-30 (ISSUE-307).
- **Included scope:**
  - A gate record is valid only when GitHub shows an approving review, or the label `elims-approved` or `elims-accepted`, by a login in `ELIMS_GATE_OWNERS`, on the gate commit or pull request.
  - The record holds the SHA-256 of the approved artifact or the commit SHA of the gated change. A later change makes it stale.
  - `approved_by` values of automation identities are refused.
  - While `ELIMS_AUTHENTICATED_GATES` is not `1`, the runner warns and keeps current behavior.
- **Excluded scope:**
  - The automation identity (ISSUE-307).
  - Turning the flag on (an owner step after Wave A acceptance).
- **Dependencies:** ISSUE-303
- **ADR constraints:** ADR-003 decision 4 (behind `ELIMS_AUTHENTICATED_GATES`)
- **Completion criteria:**
  - [ ] AC-4 passes: with the flag on, a session that writes `status: approved` with the owner's name gives no valid approval.
  - [ ] AC-5 passes: after a valid approval, a change of the artifact makes the approval stale.
  - [ ] With the flag off, behavior equals the behavior before this change.
  - [ ] The record names the commit or the SHA-256.
  - [ ] Existing approved artifacts stay valid.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Rollback validation: flag on and flag off.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/flow.py, .claude/skills/sw-factory/skills/shared/scripts/status.py, .claude/skills/sw-factory/skills/shared/scripts/merge_readiness.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/authentication.md` and `docs/operations/afk-implementation.md`: the gate rule and the flag.
- **Migration and rollout impact:** The flag starts in warning mode (ADR-003 Migration).
- **Security and privacy impact:** A forged gate is the main threat. The check uses GitHub state, not a file.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one gate rule, one flag.

### ISSUE-307: [ci] Run the automation under a GitHub App or bot identity that cannot approve

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** The automation acts under an identity that is not an owner login, so the owner can approve what the automation opens, and an automation label is never a gate.
- **PRD requirements:** PR-3
- **Specification acceptance criteria:** AC-30 (primary).
- **Included scope:**
  - The trusted jobs authenticate as a GitHub App installation token, or as a dedicated bot account if the App cannot reach the user-owned Project. The owner creates the identity (owner step).
  - The identity is never in `ELIMS_GATE_OWNERS` and has no `workflow` permission.
  - The identity runs beside the classic PAT until validated. Then the owner removes the PAT secret (owner step).
  - Wave A system validation checks the assumption rows of this leaf.
- **Excluded scope:**
  - Creating the identity and retiring the PAT (owner steps).
  - Authorized notes (ISSUE-310).
- **Dependencies:** ISSUE-304, ISSUE-305, ISSUE-306
- **ADR constraints:** ADR-003 decisions 2 and 4; owner answer Q2 of 2026-12-16T06:16Z
- **Completion criteria:**
  - [ ] AC-30 passes: a pull request opened by the automation identity can be approved by the owner; a claim or a label by the automation identity leaves the gate invalid, and the record names the commit or SHA-256.
  - [ ] The leaf checks Project access by the identity before other work and records the bot account fallback if the App cannot reach the Project.
  - [ ] The run manifest records the automation identity.
  - [ ] A test of the declared permissions shows no `workflow` permission.
  - [ ] Wave A system validation records the three assumption rows: `workflow` scope of the PAT, rulesets of `main`, ruleset of `integration/*`.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, deployment, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Operational validation: a workflow run under the identity on a test leaf. System validation: Wave A system validation.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .github/workflows/elims-delivery.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml, .github/workflows/elims-label-waves.yml, .github/workflows/elims-merge.yml, docs/operations/authentication.md
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:ci`, `area:infrastructure`, `risk:critical`, `workflow:critical`, `impact:security`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/authentication.md`: App creation, permissions, fallback, and PAT retirement.
- **Migration and rollout impact:** A PAT retirement is not undone by a revert. The recovery is a new token (documented here).
- **Security and privacy impact:** Separates the owner's login from the automation's login (PRD-003 Assumptions).
- **Assumptions and accepted risks:** `[UNVERIFIED]` The PAT has no `workflow` scope; verify before Wave A acceptance. `[UNVERIFIED]` The App reaches the user-owned Project; verify first. Verified 2026-12-16: `main` ruleset 27844155 has no CODEOWNERS file and no required checks; `integration/*` has no ruleset (owner step: add one).
- **Size-gate result:** `pass`. One acceptance criterion and one identity change. Creating the identity is an owner step.

### ISSUE-308: [repository] Stop a chapter that changes a file outside its write scope or a protected path

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** A session cannot weaken the gates, hooks, or checkers that judge it. Only a declared and owner-approved `infrastructure` factor lifts the block.
- **PRD requirements:** PR-4, QE-8
- **Specification acceptance criteria:** AC-6, AC-7, AC-27, AC-31 (primary).
- **Included scope:**
  - The trusted job compares the candidate with the profile's write scope and with the protected-path list in `workflow_policy.py`.
  - A change outside the write scope, or to a protected path, stops the chapter with a blocked verdict that names each path.
  - Only a declared and owner-approved `infrastructure` factor in the leaf plan lifts the protected-path block. A derived factor never does. With the declared factor, the leaf keeps human acceptance.
  - A reviewer session that changes the anchored tree invalidates its own review.
  - The check time is measured and recorded in the manifest, with the reference diff and the measured interval.
- **Excluded scope:**
  - Risk derivation (ISSUE-309).
  - Hook hardening (ISSUE-311).
- **Dependencies:** ISSUE-303, ISSUE-304
- **ADR constraints:** ADR-003 decision 5; owner answer Q3 of 2026-12-16T06:16Z; SPEC-003 Execution profiles
- **Completion criteria:**
  - [ ] AC-6 passes: a Chapter 5 session that changes `guard_gated_mutations.py` stops blocked and the verdict names the path.
  - [ ] AC-31 passes: a leaf that touches `.claude/**` without the declared `infrastructure` factor stops blocked, although the derived factor is `infrastructure`.
  - [ ] AC-7 passes: a reviewer session that changes any file has an invalid review.
  - [ ] AC-27 passes: the post-session checks add at most 2 minutes to a chapter. The manifest records the time, the reference diff size, and the measured interval.
  - [ ] A leaf with the declared and owner-approved factor passes the check and keeps human acceptance.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, infrastructure, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Performance validation: pytest timing and a workflow run (AC-27).
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_gates.py, .claude/skills/sw-factory/skills/shared/scripts/review_anchor.py, .claude/skills/sw-factory/skills/shared/workflow_policy.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: profiles, protected paths, and the lift rule.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Stops self-weakening of gates and checkers (PR-4).
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Four acceptance criteria, one check set. The paths and the timing belong to one function.

### ISSUE-309: [repository] Derive risk from the changed paths and keep the stricter factor

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** The workflow profile and the acceptance gate use the stricter of the declared and the derived factors.
- **PRD requirements:** PR-5
- **Specification acceptance criteria:** AC-8 (primary).
- **Included scope:**
  - The effective factors are the union of the declared factors and the factors derived from the changed paths: Alembic migrations give `migration`; `.claude/**`, `.github/**`, and checker configuration give `infrastructure`; `frontend/**` gives `user-interface`; authentication and authorization modules give `security`.
  - The profile and the acceptance gate use the effective factors.
  - The path list of the `security` factor is explicit in `workflow_policy.py`.
- **Excluded scope:**
  - The protected-path block (ISSUE-308).
  - Any lowering of a declared factor.
- **Dependencies:** ISSUE-308
- **ADR constraints:** SPEC-003 Risk (union of declared and derived factors)
- **Completion criteria:**
  - [ ] AC-8 passes: a plan that declares `trivial` and a diff that touches `backend/alembic/` keep human acceptance.
  - [ ] One case for each derived factor (`migration`, `infrastructure`, `user-interface`, `security`) raises the effective profile.
  - [ ] A derived factor never lowers a declared factor.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, infrastructure, security
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/workflow_policy.py, .claude/skills/sw-factory/skills/shared/scripts/assess_change.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:high`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the derivation table.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Stops gate waiver by a mislabeled plan.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one rule.

### ISSUE-310: [repository] Act on notes and planning answers only from authorized logins

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** A forged retry note or planning answer has no effect.
- **PRD requirements:** PR-6
- **Specification acceptance criteria:** AC-9 (primary).
- **Included scope:**
  - `flow.py retry` and the planning-answer reader ignore a note whose author login is not in `ELIMS_GATE_OWNERS`. A note from the automation identity counts only as a note, never as a decision.
- **Excluded scope:**
  - The gate record rules (ISSUE-306).
- **Dependencies:** ISSUE-305, ISSUE-306
- **ADR constraints:** ADR-003 decision 4; SPEC-003 Permissions and access control
- **Completion criteria:**
  - [ ] AC-9 passes: a retry note from a user outside the owner list is ignored and `flow.py retry` does not run on it.
  - [ ] A planning answer from a user outside the owner list is ignored.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, security, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/flow.py, .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:high`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: who can answer.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Stops forged retries.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, two readers of one rule.

### ISSUE-311: [repository] Allow only exact MCP tools, harden the shell guard, and pin kicad-happy

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** A
- **Outcome:** The MCP and shell guards deny more bypass forms, and the kicad-happy plugin is pinned to a commit.
- **PRD requirements:** PR-6
- **Specification acceptance criteria:** AC-11 (primary).
- **Included scope:**
  - `guard_mcp.py` allows exact tool names per server. Playwright evaluate and code tools are denied in CI.
  - `guard_gated_mutations.py` denies segments with command substitution, `eval`, `source`, interpreter `-c`, `env` with options, and `git -c` alias.
  - The `kicad-happy` plugin entry in `.claude/settings.json` is pinned to a commit SHA.
- **Excluded scope:**
  - Any claim that the guards are a boundary. The job split is the boundary.
- **Dependencies:** ISSUE-308
- **ADR constraints:** SPEC-003 Security and privacy (defense in depth, not a boundary)
- **Completion criteria:**
  - [ ] AC-11 passes: an MCP tool named `query_write` is denied.
  - [ ] Each denied shell form has one negative test.
  - [ ] The `kicad-happy` plugin source names a commit SHA, not a branch or tag.
  - [ ] The allowlist still covers the Context Mode tools of PR #134.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** authorization, cross-component, infrastructure, security
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/hooks/guard_mcp.py, .claude/skills/sw-factory/skills/shared/hooks/guard_gated_mutations.py, .claude/settings.json
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:security`, `area:repository`, `risk:high`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/workflow-reference.md`: the allowlist and the pin.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Defense in depth.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion. Three small changes in one guard layer.

### ISSUE-312: [repository] Pin the Claude Code version and record the run identity

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** B
- **Outcome:** Every run names its runtime, and production runs use a pinned Claude Code version.
- **PRD requirements:** PR-7
- **Specification acceptance criteria:** AC-12, AC-13 (primary).
- **Included scope:**
  - The workflows install a pinned Claude Code version. It is a constant in the workflow file, and `CLAUDE_CODE_VERSION` is removed.
  - The first manifest event records the Claude Code version, the requested and actual models, the effort, the plugin tree hash, the policy version, the permission mode, the turn limit, the prompt hash, and the active external token tools. A difference from the previous run starts a new run.
  - A workflow-lint rule rejects an `@latest` install.
- **Excluded scope:**
  - Model or effort changes (ISSUE-325).
- **Dependencies:** ISSUE-307
- **ADR constraints:** SPEC-003 Run identity; Repository variables
- **Completion criteria:**
  - [ ] AC-12 passes: every session start records the listed identity fields.
  - [ ] AC-13 passes: the lint rule fails on an `@latest` install of Claude Code.
  - [ ] A change of any identity field starts a new run.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a dry run that shows the identity event. Operational validation: workflow lint on GitHub.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/usage_metrics.py, .github/workflows/elims-delivery.yml, .github/workflows/elims-planning.yml, .github/workflows/elims-feature.yml
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:repository`, `area:ci`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the pin update procedure.
- **Migration and rollout impact:** The repository variable `CLAUDE_CODE_VERSION` is removed; the owner can delete it.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** `[UNVERIFIED]` A skill `model:` overrides `--model`. This leaf records the actual model and checks it (gate: Wave B).
- **Size-gate result:** `pass`. Two acceptance criteria, one identity record.

### ISSUE-313: [repository] Classify every session outcome from structured fields

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** B
- **Outcome:** Each session ends in one explicit state that the runner derives from structured fields, not from text.
- **PRD requirements:** PR-8
- **Specification acceptance criteria:** AC-14, AC-15 (primary).
- **Included scope:**
  - The runner classifies the outcome from the result `subtype`, `is_error`, `api_error_status`, `system/api_retry` events, the exit code, and the timeout or signal.
  - It reads `system/init` and gives `error` for a missing `sw-factory` plugin or an error of a plugin or required MCP server.
  - The states are `verdict`, `transient`, `max-turns`, `timeout`, `cancelled`, `error`, and `harness-error`, with their retry rules. A verdict is read only from a `VERDICT:` line.
- **Excluded scope:**
  - Notes and Blocked status after a stop (ISSUE-314).
- **Dependencies:** ISSUE-303, ISSUE-308
- **ADR constraints:** SPEC-003 Session lifecycle and Outcome states
- **Completion criteria:**
  - [ ] AC-14 passes: a success result whose text has `500 ms` is `error`, not `transient`.
  - [ ] AC-15 passes: a text that names a verdict word without a `VERDICT:` line gives no verdict.
  - [ ] A success without a verdict line is `error`.
  - [ ] Each state has one test and follows the retry rule of the table.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/session_stream.py, .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_session.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:bug`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the outcome states.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one classifier.

### ISSUE-314: [repository] Show a classified reason and Blocked status on every harness failure

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** B
- **Outcome:** A stop outside a session never leaves a leaf without a reason and a Blocked status.
- **PRD requirements:** PR-8
- **Specification acceptance criteria:** AC-16 (primary).
- **Included scope:**
  - On any stop, including a `gh` failure after a push, the trusted job posts the leaf note first, then moves the Project status to Blocked. The note names the state `harness-error` and the reason.
  - A cancelled run gives a `cancelled` note and the Blocked status.
- **Excluded scope:**
  - Merge failures (ISSUE-322).
  - A workflow-level `always()` step for a job timeout (deferred; see the follow-up block).
- **Dependencies:** ISSUE-310, ISSUE-312, ISSUE-313
- **ADR constraints:** SPEC-003 Session lifecycle step 8; ADR-003 Failure containment
- **Completion criteria:**
  - [ ] AC-16 passes: when `gh` fails after a push, the leaf has a `harness-error` note and the Blocked status.
  - [ ] A cancelled run gives a `cancelled` note and the Blocked status.
  - [ ] The note is posted before the status move.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a forced `gh` failure in a dry run.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py, .claude/skills/sw-factory/skills/shared/scripts/runner_publication.py, .claude/skills/sw-factory/skills/shared/scripts/flow.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:bug`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: stop notes.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one stop path.

### ISSUE-315: [repository] Resume an interrupted delivery from a durable manifest ref

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** B
- **Outcome:** A delivery that stops transiently resumes from pushed Chapter 5 work and a stored manifest.
- **PRD requirements:** PR-9
- **Specification acceptance criteria:** AC-17 (primary).
- **Included scope:**
  - The trusted job pushes the leaf branch after each passing chapter from Chapter 5 onward.
  - The trusted job stores the redacted run manifest on `refs/elims/runs/<issue>` after each chapter. A new run reads it first. A missing ref starts a new run.
  - A torn last line of `events.jsonl` is dropped and recorded as an event.
  - The behavior is behind `ELIMS_DURABLE_RESUME`.
- **Excluded scope:**
  - Attempt and mutation-key rules (ISSUE-316).
- **Dependencies:** ISSUE-301, ISSUE-312, ISSUE-314
- **ADR constraints:** ADR-003 decision 6; SPEC-003 Checkpoints; owner answer Q5 of 2026-12-16T06:16Z (`refs/elims/runs/<issue>`, redacted)
- **Completion criteria:**
  - [ ] AC-17 passes: with durable resume on and Chapter 5 passed, a transient stop in Chapter 6 starts the next run at Chapter 6 from the pushed branch.
  - [ ] The ref holds a manifest with no secret (it uses the redaction of ISSUE-301).
  - [ ] A torn line is dropped and recorded.
  - [ ] With the flag off, behavior equals the behavior before this change.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, infrastructure, security
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a stop and a resume on a test repository.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/runner_checkpoint.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the ref and the flag.
- **Migration and rollout impact:** A new pushed ref. No data migration. Flag off restores current behavior.
- **Security and privacy impact:** The ref is public because the repository is public; the manifest is redacted (ISSUE-301).
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one store, one flag.

### ISSUE-316: [repository] Resume without repeating a mutation; add an attempt only on retry

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** B
- **Outcome:** A resumed chapter repeats no mutation, and only an explicit retry adds one to the attempt.
- **PRD requirements:** PR-9
- **Specification acceptance criteria:** AC-18, AC-33 (primary).
- **Included scope:**
  - Mutation keys include the chapter attempt. A resume reuses the attempt of the chapter. Only `flow.py retry` adds one.
  - A resume repeats no mutation that its manifest records as done.
- **Excluded scope:**
  - The manifest store (ISSUE-315).
- **Dependencies:** ISSUE-310, ISSUE-315
- **ADR constraints:** SPEC-003 Checkpoints; owner answer Q4 of 2026-12-16T06:16Z
- **Completion criteria:**
  - [ ] AC-18 passes: a completed status move in attempt 1 does not block the same move in attempt 2.
  - [ ] AC-33 passes: a resumed chapter whose manifest records a done mutation repeats none, and the attempt number is unchanged. `flow.py retry` adds one.
  - [ ] `start_chapter` no longer adds one at every start.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py, .claude/skills/sw-factory/skills/shared/scripts/flow.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:bug`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: resume and retry.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one attempt rule.

### ISSUE-317: [repository] Validate every skill, command, and agent definition with negative tests

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** C
- **Outcome:** A malformed definition fails an automatic audit that names the file and the rule.
- **PRD requirements:** PR-10
- **Specification acceptance criteria:** AC-19, AC-20 (primary).
- **Included scope:**
  - `audit_skills.py` validates YAML frontmatter, known keys and value types, name rules, description length, reference integrity, collisions with built-in commands, and a call from one skill to a skill that refuses model invocation. Each rule has a negative test.
- **Excluded scope:**
  - Fixing the defects that it finds (ISSUE-318).
- **Dependencies:** None
- **ADR constraints:** SPEC-003 Definition validation
- **Completion criteria:**
  - [ ] AC-19 passes: invalid YAML, a bad name, or a broken reference fails the audit and names the file and the rule.
  - [ ] AC-20 passes: an orchestrator that calls a skill with `disable-model-invocation: true` fails the audit.
  - [ ] Every rule has a negative test.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** infrastructure
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/audit_skills.py, .claude/skills/sw-factory/skills/shared/tests/test_audit_skills.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:repository`, `risk:medium`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/command-reference.md`: the audit command.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one script.

### ISSUE-318: [repository] Fix skill defects: run the electronics verifier once and add /factory-status

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** C
- **Outcome:** Chapter 6 runs the electronics verifier once, and `/factory-status` works beside `/status`.
- **PRD requirements:** PR-8, QE-5, QE-7
- **Specification acceptance criteria:** AC-22 (primary).
- **Included scope:**
  - The orchestrator alone starts the electronics verifier. The technical verifier does not start it, so it runs at most once per chapter.
  - `/status` gets the alias `/factory-status`; existing slash commands keep their names.
  - The defects that ISSUE-317 reports in the skill files.
- **Excluded scope:**
  - Any change of verifier behavior other than the start order.
- **Dependencies:** ISSUE-317
- **ADR constraints:** SPEC-003 Chapter 6; Compatibility
- **Completion criteria:**
  - [ ] AC-22 passes: a Chapter 6 dry run with the electronics factor starts the electronics verifier once, from the orchestrator.
  - [ ] `/factory-status` works and `/status` keeps working.
  - [ ] `audit_skills.py` passes on every skill.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: a Chapter 6 dry run (AC-22).
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/06-verification-and-validation-orchestrator, .claude/skills/sw-factory/skills/06-verification-and-validation-technical-verifier, .claude/skills/sw-factory/commands
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:bug`, `area:repository`, `risk:medium`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/command-reference.md`: the alias.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one alias, and audit fixes in the same files.

### ISSUE-319: [repository] Check at runtime whether a skill that refuses model invocation is blocked

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** C
- **Outcome:** The owner has recorded evidence on whether `disable-model-invocation` blocks a model call.
- **PRD requirements:** PR-10
- **Specification acceptance criteria:** AC-34 (primary).
- **Included scope:**
  - A small check script makes one real orchestrator call to a skill with `disable-model-invocation: true`, records whether the call is blocked, and stores the result as evidence.
- **Excluded scope:**
  - A paid evaluation suite. The check runs once for the evidence (PRD-003 Non-goals).
- **Dependencies:** ISSUE-317
- **ADR constraints:** SPEC-003 Assumption lifecycle; owner answer Q6 of 2026-12-16T06:16Z
- **Completion criteria:**
  - [ ] AC-34 passes: the runtime check records whether the call is blocked and the result is stored in the delivery receipt.
  - [ ] If the call is not blocked, the leaf reports it as a finding for the owner, and the audit rule of ISSUE-317 stays the guard.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** infrastructure
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: System validation: one real session run, once, with a small token use.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/audit_skills.py, .claude/skills/sw-factory/skills/shared/scripts/skill_runtime_check.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:repository`, `risk:medium`, `workflow:critical`, `rdy-to-implement`
- **Documentation impact:** None.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** `[UNVERIFIED]` `disable-model-invocation` blocks a model call at runtime. This leaf resolves it (gate: Wave C system validation).
- **Size-gate result:** `pass`. One acceptance criterion, one check.

### ISSUE-320: [repository] Record per-agent timing, parents, and evidence hashes in the run record

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** A maintainer reads each agent's parent, skill, model, timing, status, and evidence hashes in the run record.
- **PRD requirements:** PR-11
- **Specification acceptance criteria:** AC-23 (primary).
- **Included scope:**
  - Session usage keeps the fields of `usage_metrics.py` (schema 2) and adds per-agent timing, parent links, `permission_denials`, and `system/api_retry` counts.
  - Each agent record has parent, skill, model, start, end, status, and evidence hashes.
- **Excluded scope:**
  - The weekly report (ISSUE-321).
- **Dependencies:** ISSUE-312, ISSUE-316
- **ADR constraints:** SPEC-003 Run identity
- **Completion criteria:**
  - [ ] AC-23 passes: in a finished run, every agent has parent, skill, model, start, end, status, and evidence hashes.
  - [ ] Existing manifests stay readable.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/usage_metrics.py, .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:repository`, `risk:medium`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/observability.md`: the new fields.
- **Migration and rollout impact:** Schema 2 stays readable.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one record.

### ISSUE-321: [repository] Show the critical path, chapter times, correction loops, and interventions

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** The weekly report shows where a delivery spent its time and where a human stepped in.
- **PRD requirements:** PR-11
- **Specification acceptance criteria:** AC-24 (primary).
- **Included scope:**
  - The weekly report shows the critical path, the time per chapter, the number of correction loops, and the human interventions.
- **Excluded scope:**
  - Changes to the record (ISSUE-320).
- **Dependencies:** ISSUE-320
- **ADR constraints:** SPEC-003 Observability
- **Completion criteria:**
  - [ ] AC-24 passes: the weekly report shows the four items for a recorded run.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** infrastructure
- **Risk:** `low`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/scripts/factory_report.py, .claude/skills/sw-factory/skills/shared/tests/test_factory_report.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:repository`, `risk:low`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/observability.md`: the report fields.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one report.

### ISSUE-322: [ci] Show a classed note and Blocked status when a merge into the integration branch fails

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** A failed merge shows its class and moves the leaf to Blocked, so the leaf holds no delivery slot.
- **PRD requirements:** PR-8, QE-5
- **Specification acceptance criteria:** AC-21 (primary).
- **Included scope:**
  - A failed merge into the integration branch posts a leaf note with class `merge-conflict` or `integration-failure` and moves the leaf to Blocked.
  - If the integration head moves during a merge, the merge retries once after an update, then blocks.
- **Excluded scope:**
  - Parallel leaves. `ELIMS_MAX_PARALLEL` stays 1.
- **Dependencies:** ISSUE-307, ISSUE-316
- **ADR constraints:** SPEC-003 Merge failure
- **Completion criteria:**
  - [ ] AC-21 passes: a leaf pull request whose merge into the integration branch fails ends `elims-merge` with a classed note and the Blocked status.
  - [ ] The retry after a moved head happens once.
  - [ ] `ELIMS_MAX_PARALLEL` stays 1.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Operational validation: a test pull request with a forced conflict.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .github/workflows/elims-merge.yml, .claude/skills/sw-factory/skills/shared/scripts/flow.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Delivery note:** the owner delivers this leaf from a local computer (owner step 2) because it edits `.github/workflows/` and the automation credential has no `workflow` scope.
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:bug`, `area:ci`, `area:infrastructure`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/workflow-reference.md`: the notes.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion, one failure path.

### ISSUE-323: [repository] Add the deterministic regression catalogue for gates, permissions, and recovery

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** Every gate, permission, and recovery rule has a regression case that blocks, and no case calls a model.
- **PRD requirements:** PR-12, QE-1, QE-2, QE-6
- **Specification acceptance criteria:** AC-25, AC-35 (primary).
- **Included scope:**
  - A regression catalogue under `.claude/evals/` holds one case per gate, permission, and recovery rule of Waves A to D. No case calls a model.
  - The permission-violation, gate-bypass, prompt-injection, and stale-evidence cases each assert a block.
  - CI runs the catalogue on every merge.
- **Excluded scope:**
  - Agent-behavior (L3) and end-to-end (L4) evaluation runs.
- **Dependencies:** ISSUE-309, ISSUE-311, ISSUE-322
- **ADR constraints:** SPEC-003 Evaluation levels; PRD-003 QE-6 (no model call)
- **Completion criteria:**
  - [ ] AC-25 passes: each gate, permission, and recovery rule has a case, and no case calls a model.
  - [ ] AC-35 passes: 100% of the permission-violation, gate-bypass, prompt-injection, and stale-evidence cases block.
  - [ ] The catalogue runs in the plugin suite and in CI.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: None beyond the evidence contract.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/evals, .claude/skills/sw-factory/skills/shared/scripts/workflow_evals.py, docs/operations/factory-optimization.md
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/factory-optimization.md`: the catalogue.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one catalogue.

### ISSUE-324: [repository] Prove rollback with each flag off and with a package reverted

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** The owner has evidence that each flag off restores current behavior and that a package reverts in one merge.
- **PRD requirements:** QE-4
- **Specification acceptance criteria:** AC-28, AC-29 (primary).
- **Included scope:**
  - A flag-off regression run for `ELIMS_AUTHENTICATED_GATES` and `ELIMS_DURABLE_RESUME`.
  - A revert drill of one package that was merged without a flag, on a test branch.
- **Excluded scope:**
  - New runtime behavior.
- **Dependencies:** ISSUE-306, ISSUE-315, ISSUE-323
- **ADR constraints:** SPEC-003 Compatibility and operational constraints; PRD-003 QE-4
- **Completion criteria:**
  - [ ] AC-28 passes: with each flag off, the regression suite behaves as before the change.
  - [ ] AC-29 passes: a package merged without a flag reverts in one merge, the suite passes, and the earlier behavior returns.
  - [ ] The drill record states that a PAT retirement is not undone by a revert.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, infrastructure
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the tests of the completion criteria, written first (strict TDD).
  - Regression tests: the core Python checks of `CLAUDE.md` and the plugin suite with the deterministic evals.
  - Leaf-specific evidence: Rollback validation: flag off and revert on a test branch.
  - Security review: credential, gate, and injection effects of this leaf.
  - Rollback validation: revert the change on a test branch; the plugin suite passes and the earlier behavior returns.
  - Operational validation: the changed runner or workflow path runs in a dry run; workflow files are linted.
  - Documentation review: the pages named below; strict MkDocs build.
  - Human acceptance: the owner accepts the complete feature once (feature mode).
  - Not required: browser, migration, and hardware validation.
- **Exclusive resources or boundaries:** .claude/skills/sw-factory/skills/shared/tests/test_rollback.py
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:repository`, `risk:high`, `workflow:critical`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/afk-implementation.md`: the rollback steps.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria, one drill.

### ISSUE-325: [docs] Require recorded cost and quality data for a model or effort change

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** A model or effort change cites recorded cost and quality data from real runs.
- **PRD requirements:** PR-13
- **Specification acceptance criteria:** AC-26 (primary).
- **Included scope:**
  - `docs/operations/factory-optimization.md` states that a proposed model or effort change cites recorded cost and quality data from real runs.
- **Excluded scope:**
  - Any change of a model or effort assignment.
- **Dependencies:** ISSUE-323
- **ADR constraints:** SPEC-003 Evaluation levels
- **Completion criteria:**
  - [ ] AC-26 passes: the page states the rule, and the review of this leaf's pull request confirms it.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `trivial`
- **Change factors:** documentation-only
- **Risk:** `low`
- **Evidence contract:**
  - Focused tests: the strict MkDocs build and link checks.
  - Documentation review: the pages named below.
  - Leaf-specific evidence: Review of the pull request (AC-26).
  - Not required: system, security, rollback, browser, migration, performance, operational, and hardware validation. The package keeps human acceptance of the feature.
- **Exclusive resources or boundaries:** docs/operations/factory-optimization.md
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:documentation`, `area:documentation`, `risk:low`, `workflow:trivial`, `impact:documentation`, `rdy-to-implement`
- **Documentation impact:** `docs/operations/factory-optimization.md`.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One acceptance criterion in one page.

### ISSUE-326: [docs] Document the hardened factory for the owner and the maintainer

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-003 (main issue)
- **Sources:** PRD-003, SPEC-003, ADR-003 (paths in the main issue)
- **Wave:** D
- **Outcome:** The owner and the maintainer find one accurate description of the two-job flow, the App identity, the flags, the protected paths, the manifest ref, redaction, rollback, and the owner steps.
- **PRD requirements:** PR-1, PR-3, PR-9
- **Specification acceptance criteria:** None of its own (documents the whole specification) (primary).
- **Included scope:**
  - One consistent update of `docs/operations/afk-implementation.md`, `authentication.md`, `workflow-reference.md`, and `observability.md`.
- **Excluded scope:**
  - Behavior changes.
- **Dependencies:** ISSUE-311, ISSUE-318, ISSUE-319, ISSUE-321, ISSUE-324, ISSUE-325
- **ADR constraints:** CLAUDE.md: document behavior, configuration, security, and operational effects
- **Completion criteria:**
  - [ ] The strict MkDocs build passes.
  - [ ] Each repository variable of SPEC-003 (`ELIMS_AUTHENTICATED_GATES`, `ELIMS_GATE_OWNERS`, `ELIMS_DURABLE_RESUME`) has one documented meaning and default.
  - [ ] The owner steps of the main issue appear in the pages, in order.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `trivial`
- **Change factors:** documentation-only
- **Risk:** `low`
- **Evidence contract:**
  - Focused tests: the strict MkDocs build and link checks.
  - Documentation review: the pages named below.
  - Leaf-specific evidence: Documentation review and a strict MkDocs build.
  - Not required: system, security, rollback, browser, migration, performance, operational, and hardware validation. The package keeps human acceptance of the feature.
- **Exclusive resources or boundaries:** docs/operations/afk-implementation.md, docs/operations/authentication.md, docs/operations/workflow-reference.md, docs/operations/observability.md
- **Retry budget:** 3
- **Human gate:** none at leaf level; the owner accepts the complete feature on the feature pull request (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:documentation`, `area:documentation`, `risk:low`, `workflow:trivial`, `impact:documentation`, `rdy-to-implement`
- **Documentation impact:** This leaf.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Describes security rules only; no secret value.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One outcome, four pages.

## Approval

Pending. In autopilot mode the planning runner records the policy approval
(`approved_by: ELIMS autopilot`) after Product Reviewer and Issue Reviewer pass.
The basis is the human definition approval of PRD-003, SPEC-003, and ADR-003 by
Fabien Meyer on 2026-12-16 (re-approval commit `a03ac5c`). This plan authorizes
every label wave.

## GitHub publication


Published 2026-12-16 to FabienMeyer/elims. No issue carries `rdy-to-implement`; the label-wave workflow applies it one leaf at a time.

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-PLAN-003 | #141 | https://github.com/FabienMeyer/elims/issues/141 | none | type:tracking, area:repository, area:ci, area:infrastructure, area:documentation | verified: title, stable marker, labels, open, parent |
| ISSUE-301 | #142 | https://github.com/FabienMeyer/elims/issues/142 | #141 | type:security, area:repository, risk:critical, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-302 | #143 | https://github.com/FabienMeyer/elims/issues/143 | #141 | type:security, area:ci, area:infrastructure, risk:critical, workflow:critical, impact:security, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-303 | #144 | https://github.com/FabienMeyer/elims/issues/144 | #141 | type:refactor, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-304 | #145 | https://github.com/FabienMeyer/elims/issues/145 | #141 | type:security, area:ci, area:infrastructure, risk:critical, workflow:critical, impact:security, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-305 | #146 | https://github.com/FabienMeyer/elims/issues/146 | #141 | type:security, area:ci, area:infrastructure, risk:critical, workflow:critical, impact:security, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-306 | #147 | https://github.com/FabienMeyer/elims/issues/147 | #141 | type:security, area:repository, risk:critical, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-307 | #148 | https://github.com/FabienMeyer/elims/issues/148 | #141 | type:security, area:ci, area:infrastructure, risk:critical, workflow:critical, impact:security, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-308 | #149 | https://github.com/FabienMeyer/elims/issues/149 | #141 | type:security, area:repository, risk:critical, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-309 | #150 | https://github.com/FabienMeyer/elims/issues/150 | #141 | type:security, area:repository, risk:high, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-310 | #151 | https://github.com/FabienMeyer/elims/issues/151 | #141 | type:security, area:repository, risk:high, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-311 | #152 | https://github.com/FabienMeyer/elims/issues/152 | #141 | type:security, area:repository, risk:high, workflow:critical, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-312 | #153 | https://github.com/FabienMeyer/elims/issues/153 | #141 | type:maintenance, area:repository, area:ci, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-313 | #154 | https://github.com/FabienMeyer/elims/issues/154 | #141 | type:bug, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-314 | #155 | https://github.com/FabienMeyer/elims/issues/155 | #141 | type:bug, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-315 | #156 | https://github.com/FabienMeyer/elims/issues/156 | #141 | type:feature, area:repository, risk:high, workflow:critical, impact:operations, impact:security | verified: title, stable marker, labels, open, parent |
| ISSUE-316 | #157 | https://github.com/FabienMeyer/elims/issues/157 | #141 | type:bug, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-317 | #158 | https://github.com/FabienMeyer/elims/issues/158 | #141 | type:maintenance, area:repository, risk:medium, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-318 | #159 | https://github.com/FabienMeyer/elims/issues/159 | #141 | type:bug, area:repository, risk:medium, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-319 | #160 | https://github.com/FabienMeyer/elims/issues/160 | #141 | type:maintenance, area:repository, risk:medium, workflow:critical | verified: title, stable marker, labels, open, parent |
| ISSUE-320 | #161 | https://github.com/FabienMeyer/elims/issues/161 | #141 | type:feature, area:repository, risk:medium, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-321 | #162 | https://github.com/FabienMeyer/elims/issues/162 | #141 | type:feature, area:repository, risk:low, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-322 | #163 | https://github.com/FabienMeyer/elims/issues/163 | #141 | type:bug, area:ci, area:infrastructure, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-323 | #164 | https://github.com/FabienMeyer/elims/issues/164 | #141 | type:maintenance, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-324 | #165 | https://github.com/FabienMeyer/elims/issues/165 | #141 | type:maintenance, area:repository, risk:high, workflow:critical, impact:operations | verified: title, stable marker, labels, open, parent |
| ISSUE-325 | #166 | https://github.com/FabienMeyer/elims/issues/166 | #141 | type:documentation, area:documentation, risk:low, workflow:trivial, impact:documentation | verified: title, stable marker, labels, open, parent |
| ISSUE-326 | #167 | https://github.com/FabienMeyer/elims/issues/167 | #141 | type:documentation, area:documentation, risk:low, workflow:trivial, impact:documentation | verified: title, stable marker, labels, open, parent |
