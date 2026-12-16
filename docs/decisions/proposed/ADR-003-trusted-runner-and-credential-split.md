---
id: ADR-003
title: Trusted runner, credential split, and authenticated gates for the software factory
status: proposed
date: 2026-12-16
decision_makers: []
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

An ADR is necessary. The decision sets the trust boundary for every later
factory change, changes how credentials flow in CI, and is costly to reverse
once approvals depend on it.

## Decision drivers and constraints

- Enforcement must come from runtime controls, not instructions or command
  text parsing.
- Keep the Python harness, the Claude Code CLI, and GitHub Actions.
- Keep the existing PAT until a replacement is validated.
- Keep the GitHub Projects integration working.
- A modified harness must not be the only judge of its own policy.

## Considered alternatives

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| A. Runner keeps the PAT; sessions get a read-only `GITHUB_TOKEN`; runner code from the base commit | No new authentication; closes both critical findings | Sessions cannot do GitHub writes themselves | High: env change in three workflows |
| B. As A, plus a GitHub App installation token for the runner | Short-lived, repository-scoped credential | App setup; user-owned Project access by an App needs checking | Medium |
| C. Keep the PAT in sessions; harden the hooks and use a sandbox network allowlist | Few workflow changes | Hooks are bypassable; the token stays readable by the session | High, but weak |
| D. Separate publication job that applies a plan file written by the session | Strong isolation | Large redesign of the runner and the Project flow | Low |

## Decision

Choose alternative A now and keep B as the next step.

1. **Credential split.** The `claude` child process gets an environment that
   the runner builds: no PAT, no OAuth token other than
   `CLAUDE_CODE_OAUTH_TOKEN`, and `GH_TOKEN` set to the job's read-only
   `GITHUB_TOKEN`. Checkout uses `persist-credentials: false`. The runner
   performs every push, pull request, label, comment, and Project change with
   the PAT in its own subprocesses.
2. **Trusted code.** Each privileged job checks out the base SHA (or `main`)
   to a separate directory and runs the runner, `flow.py`, the GitHub helpers,
   the hooks, and the policy from there. The session's `--plugin-dir` points to
   that trusted copy. Candidate code runs only in jobs without secrets.
3. **Post-session checks.** After each session the trusted runner compares the
   session's changes with the profile's write scope and the protected-path
   list, and derives risk factors from changed paths.
4. **Authenticated gates.** A gate is valid only when GitHub shows an
   approving review or an `elims-approved` or `elims-accepted` label applied by
   a login in `ELIMS_GATE_OWNERS`, and the record holds the SHA-256 of the
   artifact. This sits behind `ELIMS_AUTHENTICATED_GATES` until validated.
5. **Runner decomposition.** Split `afk_delivery.py` into a session module
   (command, run, stream parse, classification), a chapter-gates module (pure
   evidence and path checks), a publication module (transition table with
   per-attempt keys), and a checkpoint module on top of `RunManifest`.
   `afk_planning.py` and `afk_feature.py` use the session module.
6. **No new framework.** The CLI's `stream-json` output is the execution
   adapter. The Claude Agent SDK is not adopted.

## Consequences

### Positive

- Both critical findings close without new credentials.
- Gates hold against an agent that ignores instructions.
- The runner parts become testable without a repository or GitHub.

### Negative

- Skills that run `gh` writes inside a session must hand the action to the
  runner. The issue publisher becomes a runner step.
- Privileged jobs need a second checkout.
- Approval needs one GitHub action by the owner, in addition to `/approve`.

### Risks

- A read the session needs is not covered by `GITHUB_TOKEN`. Mitigation: stub
  session test before rollout.
- The second checkout drifts from the candidate in shared helpers.
  Mitigation: the trusted copy is the only code that runs with secrets.

## Migration and compatibility

- Wave A1 and A2 change workflows and the runner environment with no flag;
  current behavior is kept for everything except credential exposure.
- Authenticated gates start in warning mode. Existing approved artifacts stay
  valid.
- Slash commands keep their names.

## Failure containment, rollback, and recovery

- Each package is one squash merge to revert.
- Flags off restore current behavior for gates, durable resume, and parallel
  Chapter 6.
- A failed post-session check blocks only that leaf.

## Security and operations

- The PAT is visible only to runner subprocesses. Logs are redacted before
  upload.
- The trusted copy is read-only during the session.
- Next step: replace the PAT with a GitHub App installation token
  (alternative B) after the Project access check.

## Observability

The run manifest records the trusted SHA, the profile, the environment keys
given to the session (names only), and every post-session check result.

## Evidence-contract coverage

| Required evidence | Architectural support or constraint | Verification boundary |
| --- | --- | --- |
| Focused tests | Pure modules for checks and classification | pytest |
| Regression tests | Existing suite runs against the trusted copy | CI |
| System validation | Stub session in a workflow run | GitHub Actions |
| Security review | Credential and gate changes | Chapter 6 security verifier and human review |
| Rollback validation | Flags and one-merge packages | Flag-off test runs |
| Operational validation | Workflow changes | GitHub Actions |
| Documentation review | Operations docs | Chapter 7 |
| Human acceptance | Critical profile | Owner |

## Verification

- Env-dump stub session: no PAT, no persisted credential.
- A leaf branch that edits `flow.py`: the merge job still runs the base copy.
- A forged approval file: refused with authenticated gates on.
- A session edit of a hook: chapter blocked.

## Approval

Pending human definition approval.

## Related documents

- [PRD-003](../../product/requirements/draft/PRD-003-software-factory-v2.md)
- [SPEC-003](../../specifications/proposed/SPEC-003-software-factory-v2.md)
- [CHANGE-003 brief](../../product/changes/CHANGE-003/brief.md)
