---
id: PRD-003
title: Software factory v2 harness hardening and parallel delivery
status: draft
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-16
approved_by: null
approved_at: null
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
reproducible and recoverable runs, and parallel execution that is measured
before it is enabled. It covers five waves in one PRD under an approved size
exception.

## Problem statement

The factory's design separates skills, agents, harness, and human gates, but
the runtime does not enforce that separation. A prompt-injected agent in a
delivery session can push, label, or move Project status with the inherited
token. The merge workflow runs scripts from the candidate branch with the
same token. Approval and acceptance records carry a self-declared name. Runs
use an unpinned Claude Code version and keep no durable checkpoint in CI.
Leaves can run in parallel with overlapping ownership, and integrated results
are not verified.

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
- Enable parallel work only where dependencies, ownership, and evidence
  permit, and only with measured results.

## Non-goals

- Replace the Python harness, the Claude Code CLI, or GitHub Actions.
- Adopt the Claude Agent SDK or an orchestration framework.
- Change ELIMS product behavior.
- Reduce reasoning quality only to reduce token use.

## User journeys and use cases

1. The owner approves a definition with an authenticated GitHub action. A
   file edit that claims an approval has no effect.
2. A delivery session tries to change a hook or a checker setting. The
   runner stops the chapter with a blocked verdict and a reason.
3. A delivery stops in Chapter 6 for a transient reason. The next run resumes
   from the pushed Chapter 5 work and repeats no completed mutation.
4. The maintainer opens a run record and sees the runtime, model, effort,
   agent tree, durations, and evidence hashes.
5. The maintainer enables parallel Chapter 6 verification for one plan and
   compares it with the sequential baseline.

## Terms and domain language

| Preferred term | Definition | Synonyms or deprecated terms | Scope and source |
| --- | --- | --- | --- |
| Trusted runner | Harness code from the base commit that holds the write credential and performs all GitHub mutations | Runner | This PRD |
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
| PR-8 | Each session ends in one explicit, classified state, and every stopped leaf shows its reason and the Blocked status. | Must | No silent stalls |
| PR-9 | An interrupted delivery resumes from durable state without loss of completed chapter work or repetition of mutations. | Must | Recovery |
| PR-10 | Skill, agent, and command definitions pass automatic validation that includes negative cases. | Must | Static correctness |
| PR-11 | Leaves run in parallel only when dependencies are satisfied, ownership does not overlap with any leaf in delivery, merges into one integration branch are serialized, and the integrated result is verified. | Must | Safe horizontal parallelism |
| PR-12 | Independent Chapter 6 verifiers can run in parallel on the same candidate, and a missing, failed, cancelled, or malformed mandatory result blocks progression. | Should | Faster verification without lost rigor |
| PR-13 | Each run produces per-agent records and a summary with the critical path, time per chapter, correction loops, and human interventions. | Should | Observability |
| PR-14 | The evaluation framework separates static, deterministic, agent-behavior, and end-to-end levels, and compares sequential and parallel execution. | Should | Evidence for decisions |
| PR-15 | Model and effort assignments change only with evaluation evidence. | Could | Cost without quality loss |

## Quality expectations

| ID | Expectation | Measure or threshold |
| --- | --- | --- |
| QE-1 | No regression | Existing plugin tests and deterministic evals pass on every merge |
| QE-2 | Violations are blocked | 100% of the permission-violation, gate-bypass, prompt-injection, and stale-evidence regression cases block |
| QE-3 | Independent validation | The harness from the base commit validates each candidate harness change |
| QE-4 | Reversible | Each package reverts in one merge, and each flag off restores current behavior |
| QE-5 | Conservative concurrency | Defaults stay at 1 leaf and sequential Chapter 6 until enabled |
| QE-6 | Measured claims | A speed or cost claim needs at least 5 paired runs per arm with the runtime, models, and effort pinned |
| QE-7 | Command compatibility | Existing slash commands keep working or have an alias |
| QE-8 | Low overhead | Deterministic post-session checks add at most 2 minutes to a chapter |

## Scope

### Included

- Wave A, security: credential split, trusted privileged steps, authenticated
  gates, protected paths, diff-derived risk, identity checks, redaction, MCP
  allowlist, hook hardening as defense in depth.
- Wave B, reliability: pinned runtime, run identity, structured outcomes,
  timeouts, harness-failure notes, durable checkpoints.
- Wave C, skills: extended `audit_skills.py` and skill fixes.
- Wave D, parallelism: global ownership claims, merge serialization,
  integrated verification, parallel Chapter 6 behind a flag, local resource
  isolation.
- Wave E, evidence: per-agent records, execution summary, L1 to L4 evals,
  benchmark.

### Excluded

- A GitHub App token. It is a later change after the credential split works.
- Model or effort changes without evaluation data.
- Changes to ELIMS product code.

## Size assessment

- **Primary outcome:** factory gates and runs that hold against a
  non-compliant agent, with measured parallel delivery.
- **Independently valuable:** yes, as a whole; each wave also has value.
- **Product requirements:** 15 (maximum 12 without an approved exception)
- **Quality expectations:** 8 (maximum 8 without an approved exception)
- **Sibling outcomes excluded or deferred:** GitHub App token; model routing
  changes.
- **Dependencies on sibling PRDs:** none.
- **Size result:** exception-approved
- **Approved exception:** One PRD for all five waves. Rejected split: one PRD
  per wave, starting with security. Decision maker: Fabien Meyer, 2026-12-16,
  by decision card. Rationale: one review and one plan for one factory
  evolution.

## Assumptions

- The automation PAT has no `workflow` scope.
- The owner's GitHub login is the authority for human gates.
- Leaves of this PRD keep human acceptance because of the security factor.

## Constraints

- Work goes through the factory's own lifecycle and gates.
- The two token-optimization branches in progress merge first where files
  overlap.
- Existing authentication stays until a replacement is validated.

## Dependencies

- The token-optimization Part B work for session metrics and orchestration.
- The external token-tool integration for any new hooks or configuration.

## Risks and mitigations

| Risk | Likelihood | Impact | Product response or decision needed |
| --- | --- | --- | --- |
| Sessions need GitHub reads that the read-only token cannot give | Medium | Medium | Read-only token keeps issue and code reads; runner does writes |
| Authenticated gates break the current approval flow | Medium | High | Feature flag; old path kept until validated |
| Protected-path check blocks legitimate harness work | High | Medium | Paths stay changeable with the infrastructure factor and human acceptance |
| Parallel runs hide defects | Low | High | Off by default; benchmark compares detection rates |
| Eval runs use plan quota | High | Medium | Budget decision before L3 and L4 runs |

## Success measures

| Measure | Current baseline | Target | Evaluation method |
| --- | --- | --- | --- |
| Write credentials in session environments | PAT present | None | Env-dump regression test in CI |
| Bypass cases blocked | Not measured | 100% | Regression catalogue |
| Runs with a recorded runtime version | 0% | 100% | Run manifest audit |
| Stopped leaves with a reason and Blocked status | Not all | 100% | Harness-failure tests |
| Chapter 6 wall-clock, parallel versus sequential | Not measured | Measured, with detection rate not lower | Paired benchmark |

## Rollout and adoption considerations

Wave A and Wave C go first. Wave B, Wave E, and model work start after the
token-optimization work merges. Parallel features ship off and are enabled per
repository variable after the benchmark. `ELIMS_MAX_PARALLEL` stays at 1
until the parallel safety work is merged.

## Open questions

- Credential split: is a read-only `GITHUB_TOKEN` for sessions acceptable as
  the first step? Recommended: yes.
- Evaluation budget: about 30 paired Chapter 6 runs on Opus at high effort for
  the first benchmark. Recommended: approve, then review the variance.

## Product decisions

| Date | Decision | Decision maker | Rationale |
| --- | --- | --- | --- |
| 2026-12-16 | One PRD covers all five waves (size exception) | Fabien Meyer | One review and one plan for one factory evolution |

```text
[AGENT-DECISION] D-1: Keep the Python harness and CLI or adopt the Claude Agent SDK?
- Options: keep the CLI with `stream-json`; adopt the SDK
- Choice: keep the CLI
- Reason: the stream gives lifecycle events and usage; SDK billing with the plan token is unverified
- Reversal: an execution adapter can be added later behind the session module
```

```text
[AGENT-DECISION] D-2: Default state of parallel features?
- Options: off by default; on by default
- Choice: off by default
- Reason: conservative concurrency until the benchmark shows no detection loss
- Reversal: set the repository variable
```

## Approval

Pending human approval.

## Related documents

- [CHANGE-003 brief](../../changes/CHANGE-003/brief.md)
- [Phase 0 audit and plan](https://claude.ai/artifact/2F9Mwko1YonFigb1eGRNVA)
