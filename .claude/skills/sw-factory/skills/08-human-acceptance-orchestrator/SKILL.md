---
name: human-acceptance-orchestrator
description: Prepare and gate human E2E acceptance for one verified and documented ELIMS feature, then route an explicitly supplied human result.
argument-hint: "<leaf> <approved artifacts> <Chapter 7 report> [traceability matrix]"
disable-model-invocation: true
model: haiku
effort: low
---

# Human Acceptance Orchestrator

Run Chapter 8. Prepare the human E2E plan, stop for real human execution, and
record only an explicitly supplied result.

## Entry gate

Require Chapter 6 `verified-and-agent-validated` (or
`verification-and-validation-escalated` with the human decision in
`ISSUE-<number>-limitations.json`), Chapter 7
`documentation-complete`, the exact candidate commit, the current draft pull
request, and a complete traceability matrix. Recompute
`human_acceptance_required` from the risk, approved workflow profile, and
change factors. When it is false, return `human-acceptance-not-required`; the
AFK delivery runner handles the waiver after Chapter 7. The candidate commit
must have the same review anchor as the final Chapter 7 anchor
(`${CLAUDE_SKILL_DIR}/../shared/rules/review-anchor.md`). Return
`human-acceptance-blocked` when any gate is missing. A `risk:low` or `risk:medium` label
is not enough to waive acceptance: the approved profile and factors must also make
human acceptance unnecessary under the versioned workflow policy.

## Feature mode

In feature mode (the default delivery mode of a plan), leaves merge into the
plan's integration branch without Chapter 8, and this chapter runs once for
the whole feature. The feature runner (`afk_feature.py`) starts it headless
when every leaf is completed, with the main tracking issue as the target and
the Chapter 6 and Chapter 7 assessments of every leaf as evidence. Then:

- Require Chapter 6 `high/pass` (or `medium/escalate` with the human decision
  in `ISSUE-<number>-limitations.json`) and Chapter 7 `pass` assessments for every
  leaf instead of one leaf's reports. Compute the requirement with
  `feature_acceptance_required` from the package profile and factors and every
  leaf.
- Invoke `/human-e2e-test-author` for the complete feature: every acceptance
  criterion that needs a person, plus the threat-model and rollback checks of
  the package profile, on the head of the integration branch.
- Return `ready-for-human-acceptance` and stop. The runner commits the plan,
  pushes the integration branch, and opens the feature pull request.
- The receipt `ISSUE-<tracking-number>-acceptance.json` names the main tracking
  issue and the exact head commit of the feature pull request. After
  `human-accepted`, the human runs `/accept <feature pull request>`; the merge
  workflow merges the feature to `main` with a merge commit after CI.

## Workflow

Use `scripts/github_acceptance.py` to inspect the pull request and plan the
Chapter 8 Project transition. Run it without `--apply` first. Use `--apply`
only after explicit authorization; credentials must come from GitHub CLI or
the workflow environment.

1. Invoke `/human-e2e-test-author` in a fresh context.
2. On `plan-ready`, add the plan to the delivery evidence.
3. Plan the pull-request ready-state and Project transition to
   `Human acceptance`. Apply either external mutation only with explicit
   authorization.
4. Return `ready-for-human-acceptance` and stop. State the exact plan,
   environment, and candidate commit the human must test.
5. After a human supplies results, invoke `/acceptance-result-recorder` in a
   fresh context.
   Require the structured receipt at
   `docs/product/traceability/ISSUE-<GitHub-number>-acceptance.json` and validate
   it with `../shared/scripts/merge_readiness.py --acceptance-issue <number>
   --acceptance-commit <sha>`. The receipt must preserve the
   human identity, execution time, environment, scenario results, evidence,
   overall decision, and exact candidate commit.
6. For `human-rejected`, route each defect to the responsible chapter and
   repeat every invalidated downstream gate before requesting a new human run.
   Plan the Project transition back to `Implementation` and apply it only with
   explicit authorization.
7. For `human-blocked`, preserve the blocker and stop.
8. For `human-accepted`, tell the human to run `/accept <pull request>`. It
   moves the issue to `Ready to merge` and adds the `auto-merge` label; the
   merge workflow squash-merges when CI passes on the accepted head commit.
   Do not run `/accept` or `flow.py accept --apply` yourself.

Human execution is a hard gate. Neither this orchestrator nor another agent
may simulate the human, infer missing results, or convert a rejection or
blocker to acceptance.

## Completion report

Return `human-accepted`, `human-rejected`, `human-blocked`,
`human-acceptance-not-required` (policy-approved waiver only), or
`ready-for-human-acceptance`. Include the plan revision, candidate commit,
human-supplied evidence when available, traceability, pull-request state,
Project state, defects, limitations, and next authorized action.

Even after `human-accepted`, do not merge, deploy, close issues, or claim those
actions occurred. The human's `/accept` is the merge authorization, and the
merge workflow merges only after CI passes.
