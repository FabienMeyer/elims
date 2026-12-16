---
id: PRD-003
title: Software factory v2 harness hardening
status: approved
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-16
approved_by: Fabien Meyer
approved_at: 2026-12-16
frozen: false
frozen_by: null
frozen_at: null
freeze_reason: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_specifications: [SPEC-003]
related_prds: []
related_change_brief: docs/product/changes/CHANGE-003/brief.md
policy_version: 1.8.0
workflow_profile: critical
---

## Executive summary

The ELIMS software factory runs agent sessions that hold the maintainer's
GitHub credential, and its human gates are files that an agent can write. This
PRD makes the factory's guarantees real: no write credential in agent
sessions, authenticated human gates, deterministic checks after every session,
and reproducible and recoverable runs. Delivery stays sequential, and the
change adds no paid evaluation runs. It covers four waves in one PRD under an approved size
exception.

## Problem statement

The factory's design separates skills, agents, harness, and human gates, but
the runtime does not enforce that separation. A prompt-injected agent in a
delivery session can push, label, or move Project status with the inherited
token. The merge workflow runs scripts from the candidate branch with the
same token. Approval and acceptance records carry a self-declared name. Runs
use an unpinned Claude Code version and keep no durable checkpoint in CI. A
stop outside a session can leave a leaf without a status or a reason.

## Background and evidence

The Phase 0 audit of 2026-12-15 at commit `1a682db` found 46 issues: 2
critical, 11 high, 23 medium, and 10 low. The baseline is green: 384 plugin
tests pass and the deterministic evals pass. The audit, with file and line
evidence, is the
[Phase 0 audit and plan](https://claude.ai/artifact/2F9Mwko1YonFigb1eGRNVA).

## Users and stakeholders

| User or stakeholder | Need or interest | Impact |
| --- | --- | --- |
| Product owner | Real control of approval, acceptance, and merges to `main` | High |
| Factory maintainer | Reproducible, recoverable, observable runs | High |
| ELIMS contributors | Faster verified delivery | Medium |

## Goals

- Make every mandatory gate hold against an agent that does not follow its
  instructions.
- Make every run reproducible and every interruption recoverable.
- Use no more tokens than today: deterministic checks replace model work
  where they can.

## Non-goals

- Replace the Python harness, the Claude Code CLI, or GitHub Actions.
- Adopt the Claude Agent SDK or an orchestration framework.
- Change ELIMS product behavior.
- Reduce reasoning quality only to reduce token use.
- Run leaves or Chapter 6 verifiers in parallel.
- Add agent-behavior or end-to-end evaluation runs that use plan tokens.

## User journeys and use cases

1. The owner approves a definition with an authenticated GitHub action. A
   file edit that claims an approval has no effect.
2. A delivery session tries to change a hook or a checker setting. The
   runner stops the chapter with a blocked verdict and a reason.
3. A delivery stops in Chapter 6 for a transient reason. The next run resumes
   from the pushed Chapter 5 work and repeats no completed mutation.
4. The maintainer opens a run record and sees the runtime, model, effort,
   agent tree, durations, and evidence hashes.
5. A merge into the integration branch fails. The leaf shows the reason and
   the Blocked status, and no slot stays held.

## Terms and domain language

| Preferred term | Definition | Synonyms or deprecated terms | Scope and source |
| --- | --- | --- | --- |
| Trusted runner | Harness code from the base commit, in a job separate from the model session, that holds the write credential and performs all GitHub mutations | Runner | This PRD |
| Automation identity | The GitHub App or bot account that the trusted runner acts as; never the owner's login | Bot | This PRD |
| Protected path | A file that controls gates, policy, hooks, workflows, or checkers | Guarded file | This PRD |
| Candidate | The immutable tree that evidence is bound to | Review anchor | `review-anchor.md` |
| Execution profile | A set of runtime permissions and write scope for one kind of task | Agent role | This PRD |

## Product requirements

| ID | Requirement | Priority | Rationale |
| --- | --- | --- | --- |
| PR-1 | A model-controlled session has no credential that can change GitHub state. | Must | Closes the critical credential exposure |
| PR-2 | A privileged workflow step runs only harness code from the trusted base, never from the candidate. | Must | Closes the merge-decision takeover |
| PR-3 | An approval or acceptance is valid only when it links an authenticated action of an authorized human to the content it approves. | Must | Stops fabricated gates |
| PR-4 | A session that changes a protected path outside its write scope stops with a blocked verdict. | Must | Stops self-weakening of gates and checkers |
| PR-5 | The workflow profile and the acceptance gate use the stricter of the declared risk and the risk derived from the changed files. | Must | Stops gate waiver by a mislabeled plan |
| PR-6 | Automation acts only on notes and answers from authorized identities, and logs and evidence contain no secrets. | Must | Stops forged retries and secret leakage |
| PR-7 | Each run records the runtime, model, effort, plugin, and policy versions, and production runs use a pinned runtime. | Must | Reproducibility |
| PR-8 | Each session ends in one explicit, classified state, and every stopped leaf, including a failed merge, shows its reason and the Blocked status. | Must | No silent stalls |
| PR-9 | An interrupted delivery resumes from durable state without loss of completed chapter work or repetition of mutations. | Must | Recovery |
| PR-10 | Skill, agent, and command definitions pass automatic validation that includes negative cases. | Must | Static correctness |
| PR-11 | Each run produces per-agent records and a summary with the critical path, time per chapter, correction loops, and human interventions. | Should | Observability |
| PR-12 | Every gate, permission, and recovery rule has a deterministic regression case that runs in CI without model calls. | Should | Evidence without token cost |
| PR-13 | Model and effort assignments change only with recorded cost and quality data from real runs. | Could | Cost without quality loss |

## Quality expectations

| ID | Expectation | Measure or threshold |
| --- | --- | --- |
| QE-1 | No regression | Existing plugin tests and deterministic evals pass on every merge |
| QE-2 | Violations are blocked | 100% of the permission-violation, gate-bypass, prompt-injection, and stale-evidence regression cases block |
| QE-3 | Independent validation | The harness from the base commit validates each candidate harness change |
| QE-4 | Reversible | Each package reverts in one merge, and each flag off restores current behavior |
| QE-5 | Sequential delivery | `ELIMS_MAX_PARALLEL` stays 1 and Chapter 6 verifiers run in order |
| QE-6 | No added token use | New checks make no model calls; no paid evaluation runs are added |
| QE-7 | Command compatibility | Existing slash commands keep working or have an alias |
| QE-8 | Low overhead | Deterministic post-session checks add at most 2 minutes to a chapter |

## Scope

### Included

- Wave A, security: credential split into a session job and a trusted job,
  a GitHub App or bot identity for the automation, trusted privileged steps,
  authenticated gates, protected paths, diff-derived risk, identity checks, redaction, MCP
  allowlist, hook hardening as defense in depth.
- Wave B, reliability: pinned runtime, run identity, structured outcomes,
  timeouts, harness-failure notes, durable checkpoints.
- Wave C, skills: extended `audit_skills.py` and skill fixes.
- Wave D, evidence: per-agent records, execution summary, deterministic
  regression catalogue, merge-failure notes.

### Excluded

- Parallel leaves, parallel Chapter 6 verification, and the sequential
  versus parallel benchmark.
- Agent-behavior (L3) and end-to-end (L4) evaluation runs.
- Model or effort changes without evaluation data.
- Changes to ELIMS product code.

## Size assessment

- **Primary outcome:** factory gates and runs that hold against a
  non-compliant agent.
- **Independently valuable:** yes, as a whole; each wave also has value.
- **Product requirements:** 13 (maximum 12 without an approved exception)
- **Quality expectations:** 8 (maximum 8 without an approved exception)
- **Sibling outcomes excluded or deferred:** model routing changes; parallel delivery; agent-behavior and end-to-end evaluations.
- **Dependencies on sibling PRDs:** none.
- **Size result:** exception-approved
- **Approved exception:** One PRD for all waves. Rejected split: one PRD
  per wave, starting with security. Decision maker: Fabien Meyer, 2026-12-16,
  by decision card. Rationale: one review and one plan for one factory
  evolution.

## Assumptions

- The automation PAT has no `workflow` scope.
- The owner's GitHub login is the authority for human gates, and the
  automation never acts under that login.
- The owner creates the GitHub App or bot account.
- Leaves of this PRD keep human acceptance because of the security factor.

## Constraints

- Work goes through the factory's own lifecycle and gates.
- Build on the token-optimization Part B (PR #135) and external token tool
  (PR #134) changes that are now on `main`; do not duplicate them.
- Existing authentication stays until a replacement is validated.

## Dependencies

- PR #135: usage metrics, the check runner, reviewer context packets, and the
  metrics-only benchmark. PRD-003 extends these.
- PR #134: optional RTK and Context Mode integration. Its hook, MCP server, and
  settings fall under the protected-path and MCP rules of PRD-003.

## Risks and mitigations

| Risk | Likelihood | Impact | Product response or decision needed |
| --- | --- | --- | --- |
| Sessions need GitHub reads that the read-only token cannot give | Medium | Medium | Read-only token keeps issue and code reads; the trusted job does writes |
| The second job and the App identity need more runner redesign than planned | Medium | Medium | Wave A leaves split by job boundary and identity; Project access by the App is checked first |
| Authenticated gates break the current approval flow | Medium | High | Feature flag; old path kept until validated |
| Protected-path check blocks legitimate harness work | High | Medium | Paths stay changeable with the infrastructure factor and human acceptance |
| Deterministic checks miss agent misbehavior that only real runs show | Medium | Medium | Regression cases from real run logs; revisit L3 evals when tokens allow |

## Success measures

| Measure | Current baseline | Target | Evaluation method |
| --- | --- | --- | --- |
| Write credentials in session environments | PAT present | None | Env-dump regression test in CI |
| Bypass cases blocked | Not measured | 100% | Regression catalogue |
| Runs with a recorded runtime version | 0% | 100% | Run manifest audit |
| Stopped leaves with a reason and Blocked status | Not all | 100% | Harness-failure tests |
| Chapter 5 work lost by a later transient stop | Lost in CI | None | Durable-resume tests |

## Rollout and adoption considerations

Wave A and Wave C go first, then Wave B and Wave D. `ELIMS_MAX_PARALLEL` stays at 1.

## Open questions

- None. The owner answered the planning questions on 2026-12-16 (issue 139).

## Product decisions

| Date | Decision | Decision maker | Rationale |
| --- | --- | --- | --- |
| 2026-12-16 | One PRD covers all waves (size exception) | Fabien Meyer | One review and one plan for one factory evolution |
| 2026-12-16 | No parallel execution and no paid evaluation runs | Fabien Meyer | The plan has limited tokens |
| 2026-12-16 | The model session runs in a job without the automation credential; a second trusted job applies its output | Fabien Meyer | One job and one user cannot hide a credential (product review F1) |
| 2026-12-16 | A GitHub App or bot account runs the automation now, not later | Fabien Meyer | The owner's login must differ from the automation's (product review F2) |

```text
[AGENT-DECISION] D-1: Keep the Python harness and CLI or adopt the Claude Agent SDK?
- Options: keep the CLI with `stream-json`; adopt the SDK
- Choice: keep the CLI
- Reason: the stream gives lifecycle events and usage; SDK billing with the plan token is unverified
- Reversal: an execution adapter can be added later behind the session module
```

## Approval

Pending human approval.

## Related documents

- [CHANGE-003 brief](../../changes/CHANGE-003/brief.md)
- [Phase 0 audit and plan](https://claude.ai/artifact/2F9Mwko1YonFigb1eGRNVA)
