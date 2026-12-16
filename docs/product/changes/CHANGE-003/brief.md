---
id: CHANGE-003
title: Software factory v2 harness hardening and parallel delivery
status: draft
owner: Fabien Meyer
created: 2026-12-16
updated: 2026-12-16
policy_version: 1.8.0
factors:
  - authorization
  - cross-component
  - deployment
  - infrastructure
  - security
recommended_profile: critical
workflow_profile: critical
profile_override_by: null
profile_override_at: null
profile_override_reason: null
related_prd: docs/product/requirements/draft/PRD-003-software-factory-v2.md
---

## Desired outcome

The ELIMS software factory delivers changes with gates that a model-controlled
session cannot bypass, with reproducible and recoverable runs, and with safe
parallel execution that is measured before it is trusted.

## Affected users and value

- **Product owner (primary):** keeps real control of approval and acceptance.
  A prompt-injected agent cannot fabricate them or merge without them.
- **Factory maintainer (primary):** can reproduce, recover, and explain every
  run from recorded evidence.
- **ELIMS contributors (secondary):** get faster verified deliveries when
  parallel execution is proven safe.

## Externally observable behavior

- Agent sessions in CI hold no credential that can change GitHub state.
- Approval and acceptance require an authenticated action of the owner.
- A session that changes protected harness, policy, workflow, checker, or
  gate files stops with a blocked verdict.
- Every stopped leaf shows a classified reason and the Blocked status.
- Run records name the Claude Code version, model, effort, plugin, and policy.
- Parallel Chapter 6 verification and parallel leaves stay off until enabled.

## Affected components

`.claude/skills/sw-factory/` (skills, agents, commands, hooks, scripts, tests),
`.claude/settings.json`, `.claude/evals/`, the `elims-*` GitHub Actions
workflows, and the factory documentation in `docs/operations/`. No ELIMS
product runtime code changes.

## Reversibility and blast radius

Each work package is one squash merge to revert. Changes to runtime behavior
that are significant sit behind repository variables that default to current
behavior. The blast radius is the factory: a defect can stop deliveries or,
for the security work, leave a gate open. It does not touch production data.

## Data, security, privacy, deployment, infrastructure, and hardware effects

- **Security and authorization:** changes how credentials reach sessions and
  how human approvals are authenticated.
- **Deployment and infrastructure:** changes GitHub Actions workflows, pinned
  runtime versions, and repository variables.
- **Privacy:** session logs are redacted before upload.
- **Data and hardware:** none.

## Assumptions and unknowns

- The automation PAT has no `workflow` scope (documented, not verified).
- Branch protection and rulesets on `main` and `integration/*` are unknown.
- Whether `disable-model-invocation` blocks orchestrator calls at runtime is
  not verified.
- The variance of agent sessions, which sets the benchmark size, is unknown.

## Workflow assessment

- **Factors:** authorization, cross-component, deployment, infrastructure,
  security.
- **Recommended profile:** critical.
- **Selected profile:** critical.
- **Policy version:** 1.8.0.
- **Profile reduction:** None.

## Minimum evidence contract

| Evidence | Required | Rationale |
| --- | --- | --- |
| Focused tests | Yes | Strict TDD for each deterministic harness change |
| Regression tests | Yes | Existing plugin suite and deterministic evals must stay green |
| System validation | Yes | A dry run of each changed runner and workflow path |
| Browser validation | No | No user interface change |
| Security review | Yes | Credential, gate, and injection changes |
| Migration validation | No | No database schema change |
| Rollback validation | Yes | Each flag off and each revert restores current behavior |
| Performance validation | No | Benchmark is a success measure, not a gate |
| Operational validation | Yes | Workflows run on GitHub Actions |
| Documentation review | Yes | Operations and factory documentation change |
| Human acceptance | Yes | Critical profile |

## Open decisions

| Decision | Owner | State | Resolution |
| --- | --- | --- | --- |
| Credential split for model sessions | Fabien Meyer | Open | Recommended: read-only `GITHUB_TOKEN` for sessions, PAT kept by the runner |
| Budget for agent-behavior evals and the benchmark | Fabien Meyer | Open | Recommended: about 30 paired Chapter 6 runs, then review |
| One PRD for all five waves (size exception) | Fabien Meyer | Decided 2026-12-16 | Approved by decision card |

## Related documents

- [Phase 0 audit and plan](https://claude.ai/artifact/2F9Mwko1YonFigb1eGRNVA)
- [PRD-003](../../requirements/draft/PRD-003-software-factory-v2.md)
