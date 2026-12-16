---
id: ADR-003
title: Trusted runner, credential split, and authenticated gates for the software factory
status: accepted
date: 2026-12-16
decision_makers: [Fabien Meyer]
related_prd: PRD-003
related_specifications: [SPEC-003]
related_change_brief: docs/product/changes/CHANGE-003/brief.md
policy_version: 1.8.0
workflow_profile: critical
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
---

## Context

SPEC-003 requires that a model-controlled session cannot change GitHub state,
cannot weaken the code that judges it, and cannot fabricate a human gate.
Today the session inherits the maintainer's classic PAT, the hooks and runner
scripts load from the tree that the session edits, privileged workflow jobs
run scripts from the candidate branch, and gate records are files with a
self-declared name.

The first version of this ADR kept the PAT in the same job as the session and
removed it only from the session's environment. Product review (CHANGE-003
`product-review.md`, F1 and F2) showed that this is not a boundary: on a
GitHub-hosted runner the session runs as the same user and can read
`/proc/<pid>/environ` of the runner. It also showed that the classic PAT acts
as the owner, so a gate cannot tell the owner from the automation. The owner
answered both questions on 2026-12-16 (issue 139). This revision replaces
decisions 1 and 4 and adds a decision for the manifest store.

An ADR is necessary. The decision sets the trust boundary for every later
factory change, changes how credentials flow in CI, and is costly to reverse
once approvals depend on it.

## Decision drivers and constraints

- Enforcement must come from runtime controls, not instructions or command
  text parsing.
- A credential is hidden from a session only by a job boundary, not by
  environment filtering inside one job.
- The automation must act under an identity that differs from the owner's.
- Keep the Python harness, the Claude Code CLI, and GitHub Actions.
- Keep the GitHub Projects integration working.
- A modified harness must not be the only judge of its own policy.
- No added model token use: the split and the checks are deterministic code.

## Considered alternatives

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| A. One job; runner keeps the PAT; session environment filtered | Small change | Not a boundary: same user, `/proc` and runner memory readable (F1) | High, but rejected |
| B. As A, plus a GitHub App token | Separate identity | Same-job exposure remains | Rejected alone; its identity part is kept in decision 2 |
| C. Keep the PAT in sessions; harden hooks and sandbox | Few changes | Hooks are bypassable; token readable | Rejected |
| D. Session job without any credential; a second trusted job applies the session's output | Real boundary enforced by GitHub | Runner redesign: output handoff by artifact | Medium |

## Decision

Choose alternative D, with a GitHub App or bot account as the automation
identity.

1. **Job split.** Each chapter runs in two jobs.
   - The **session job** runs `claude -p` with `CLAUDE_CODE_OAUTH_TOKEN` and a
     read-only `GITHUB_TOKEN` only. It has no reference to the automation
     credential, and checkout uses `persist-credentials: false`. At the end it
     uploads the candidate as a git bundle plus the session log, receipts,
     and the outcome record, all redacted.
   - The **trusted job** needs the session job. It checks out the base SHA,
     runs the runner, `flow.py`, the GitHub helpers, and the policy from
     there, never from the candidate. It validates the uploaded output with
     the post-session checks and the receipt assessors, then performs every
     push, pull request, label, comment, and Project change.
2. **Automation identity.** The trusted job authenticates as a GitHub App
   installation token (or, if the App cannot reach the user-owned Project, a
   dedicated bot account). The owner creates it. The automation identity is
   never in `ELIMS_GATE_OWNERS`, and it has no `workflow` permission. The
   classic PAT is retired after the App path is validated.
3. **Trusted code.** The session's `--plugin-dir` and hooks come from a
   read-only copy of the base commit. Jobs that hold a secret never run
   candidate code.
4. **Authenticated gates.** A gate is valid only when GitHub shows an
   approving review or an `elims-approved` or `elims-accepted` label applied
   by a login in `ELIMS_GATE_OWNERS`, and the gate record holds the SHA-256 of
   the artifact or the commit SHA of the gated change. This sits behind
   `ELIMS_AUTHENTICATED_GATES` until validated.
5. **Post-session checks.** The trusted job compares the candidate with the
   profile's write scope and the protected-path list. Only a declared,
   owner-approved `infrastructure` factor lifts the protected-path block;
   factors derived from changed paths only raise risk.
6. **Manifest store.** The run manifest is stored on `refs/elims/runs/<issue>`
   by the trusted job, redacted. A resume reuses the attempt; only an
   explicit retry adds one.
7. **Runner decomposition.** Split `afk_delivery.py` into a session module
   (command, run, stream parse, classification, output bundle), a
   chapter-gates module (pure evidence and path checks), a publication module
   (transition table, run only in the trusted job), and a checkpoint module on
   top of `RunManifest`. `afk_planning.py` and `afk_feature.py` use the same
   split.
8. **No new framework.** The CLI's `stream-json` output stays the execution
   adapter. The Claude Agent SDK is not adopted.

## Consequences

### Positive

- The credential boundary is enforced by GitHub, not by the model or a hook.
- Gates distinguish the owner from the automation.
- The trusted job's checks run in code that the session cannot change.

### Negative

- Each chapter needs two jobs and an artifact handoff, which adds runner
  start-up time.
- Skills that run `gh` writes inside a session must hand the action to the
  trusted job. The issue publisher becomes a trusted-job step.
- The owner must create and install a GitHub App or a bot account.

### Risks

- A GitHub App may not reach a user-owned Project. Mitigation: check first;
  fall back to a bot account.
- The artifact handoff could carry a secret. Mitigation: redaction before
  upload and a check in the trusted job.

## Migration and compatibility

- Wave A builds the job split behind no flag for credential exposure, since
  the current state is the risk.
- The App identity runs beside the PAT until validated; then the PAT secret
  is removed.
- Authenticated gates start in warning mode. Existing approved artifacts stay
  valid.
- Slash commands keep their names.

## Failure containment, rollback, and recovery

- Each package is one squash merge to revert.
- Flags off restore current behavior for gates and durable resume.
- A failed trusted-job check blocks only that leaf and posts its reason.
- If the session job fails, the trusted job still runs to post the note and
  the Blocked status.

## Security and operations

- The automation credential exists only in the trusted job.
- Uploaded artifacts are public because the repository is public; they are
  redacted before upload.
- `integration/*` has no ruleset today; the plan adds one.

## Observability

The run manifest records the trusted SHA, the automation identity, the
profile, the session job's environment key names, and every post-session
check result.

## Evidence-contract coverage

| Required evidence | Architectural support or constraint | Verification boundary |
| --- | --- | --- |
| Focused tests | Pure modules for checks, classification, and bundle validation | pytest |
| Regression tests | Existing suite runs against the trusted copy | CI |
| System validation | A stub session job and a trusted job in a workflow run | GitHub Actions |
| Security review | Credential, identity, and gate changes | Chapter 6 security verifier and human review |
| Rollback validation | Flags off and one-merge packages | Flag-off runs and a revert |
| Performance validation | Post-session checks within 2 minutes | Manifest timing |
| Operational validation | Workflow and App changes | GitHub Actions |
| Documentation review | Operations docs | Chapter 7 |
| Human acceptance | Critical profile | Owner |

## Verification

- A stub session job reads its environment, git configuration, every
  `/proc/<pid>/environ`, and its files: no automation credential is found.
- A leaf branch that edits `flow.py`: the trusted job still runs the base copy.
- A pull request opened by the automation identity: the owner can approve it,
  and an automation label does not count as a gate.
- A session edit of a hook without a declared `infrastructure` factor: the
  chapter is blocked.

## Approval

Pending human definition approval.

## Related documents

- [PRD-003](../../product/requirements/approved/PRD-003-software-factory-v2.md)
- [SPEC-003](../../specifications/approved/SPEC-003-software-factory-v2.md)
- [CHANGE-003 brief](../../product/changes/CHANGE-003/brief.md)
- [CHANGE-003 product review](../../product/changes/CHANGE-003/product-review.md)
