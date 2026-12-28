---
name: delivery-planning-orchestrator
description: Orchestrate an approved ELIMS product package through issue shaping, independent issue review, human approval, and authorized GitHub publication.
argument-hint: "<approved PRD path> <approved specification path> <approved ADR or assessment path> <owner/repository> [passing product-review report path]"
disable-model-invocation: true
model: sonnet
---

# Delivery Planning Orchestrator

Turn one final-approved product package into a verified hierarchy of published
GitHub issues. Coordinate the Chapter 4 skills and keep one continuous handoff
from approved artifacts to authoritative issues. Do not implement the work.

## Entry gate

Use `$ARGUMENTS` to locate the PRD, specification, architecture result, exact
GitHub repository, and optional product-review report. Require:

1. Human-approved PRD, specification, and ADR or no-ADR assessment.
2. Product Reviewer `pass` for that exact package.
3. Explicit final human approval of the complete product package after that
   review.
4. An exact `owner/repository` publication target.

Run `${CLAUDE_SKILL_DIR}/../shared/scripts/validate_workflow.py` against the
supplied artifacts before accepting Issue Shaper output. The validator does not replace
human approval or review judgment. Return `delivery-planning-blocked` with the
missing evidence when an entry gate fails.

When the human resumes from [human-only] `/product-workflow-orchestrator` in
consolidated-approval mode, accept the exact provisional package with Product
Reviewer `pass`. Defer product-package and issue-plan approval to one
consolidated gate immediately before publication.

Read `docs/contributing/issues-and-branches.md` before coordinating the
workflow.

## Workflow

The shaper and publisher are human-only skills in every mode. Never start
them from the model or substitute a direct script call. Check the exact
inputs, revision and mode of each supplied result. If absent or stale,
stop and identify the pending human step. In autopilot return
`planning-needs-decision` with `## Questions` for this restriction.
Neither an approval nor a runner grant changes invocation permissions.

1. Require a human-started [human-only] `/issue-shaper` result for the approved PRD, specification, architecture
   result, and product-review report when one was supplied.
2. Let Issue Shaper question the human about material delivery boundaries and
   write the proposed issue plan. Do not answer those questions from unstated
   assumptions.
3. Invoke `/issue-reviewer` in a fresh context with the proposed plan,
   specification, and architecture result.
4. Route `revise-issue-plan` findings to Issue Shaper and repeat independent
   review until it passes. Route source-artifact findings to the responsible
   Chapter 1 or Chapter 2 shaper. Apply the shared review-convergence rule.
5. Present the exact passing plan revision and review report. Pause for explicit
   human approval of the complete issue plan. Approval of the product package
   is not approval of the issue plan.
6. After issue-plan approval, require a human-started [human-only] `/github-issue-publisher` preview
   with the approved plan, passing review report, and supplied repository. Show
   the complete intended GitHub operation list.
7. Pause for explicit human authorization of that reported GitHub mutation.
   Do not treat approval of the plan as authorization to mutate GitHub.
8. After authorization, require the human-started [human-only] `/github-issue-publisher` result with `--apply` for
   the operation list that the human authorized. If the preview changes before
   application, show the new operation list and request authorization again.
9. Require publisher verdict `published` or `already-published`. For `partial`
   or `blocked`, stop and report the exact reconciliation or permission needed.
10. Give the publisher's local-identifier-to-URL mapping to Issue Shaper so it
    can record the mapping and publication status in the approved issue plan.
    This local edit is not permission to change the approved issue definitions.
11. Verify that each implementation leaf has the authoritative
    `rdy-to-implement` label and that no tracking issue has it.

### Consolidated-approval mode

Replace steps 5 through 8 with this sequence when Product Workflow Orchestrator
requests consolidated approval:

1. Require the human-started GitHub Issue Publisher preview before writing approval metadata
   or making an external mutation.
2. Return the issue plan, issue-review pass, and complete operation preview for
   inclusion in the consolidated review bundle.
3. Treat the human's explicit approval of that exact bundle as approval of the
   issue plan and authorization of that exact GitHub operation list.
4. After the human records the decision with `/approve` (Product Workflow
   Orchestrator step 7), validate the artifacts and confirm that the preview
   is unchanged.
5. Verify the human-started publisher applied only the authorized operations. Request a new consolidated decision if the
   preview changes.

### Autopilot mode

The ELIMS planning workflow (`.claude/skills/sw-factory/skills/shared/scripts/afk_planning.py`)
starts this orchestrator headless when a human-approved definition reaches
`main`. The prompt names the mode. In autopilot mode:

- The human definition approval of the package authorizes the issue plan once
  Product Reviewer and Issue Reviewer pass. Do not request a plan approval or a
  publication authorization, and do not run `flow.py approve` or
  `flow.py approve-plan`. The runner records the policy approval
  (`approved_by: ELIMS autopilot` with an `approval_basis` that names the human
  definition approval) between the two sessions.
- Shape mode (first session): run `/product-reviewer` in a fresh context when no
  passing report covers the exact package revisions, then steps 1 to 4. Stop
  with `issue-plan-reviewed` when the proposed plan has `product_review: pass`
  and `issue_review: pass`.
- Publication mode (second session): the runner grants `--apply` for the
  publisher scripts against the named repository only. Run steps 8 to 10 for the
  policy-approved plan. Publish no `rdy-to-implement` label: the label-wave
  workflow applies it one leaf at a time. Return `delivery-planning-complete`.
- Take the recommended option for each reversible delivery decision inside the
  approved package and record it in the plan's `Agent decisions` section.
  Return `planning-needs-decision` with a `## Questions` section only for a
  human-only step with no valid result or a decision that changes approved scope or behavior, accepts a new risk, needs a
  fact outside the repository, or lowers a profile. The runner turns the
  questions into an `elims-planning` issue and resumes with the answers.
- The runner owns commits, pushes, the plan pull request, and its merge.

Continue automatically between successful steps except at human-only boundaries. A pause for human approval or mutation authorization resumes this
orchestrator at the next numbered step.

## Safety and boundaries

- Issue Shaper owns issue definitions and local plan changes.
- Issue Reviewer is read-only and runs in a fresh context.
- GitHub Issue Publisher is the only skill that mutates GitHub.
- Always preview GitHub mutations before requesting authorization.
- Publication authorization covers only the displayed operation list in the
  supplied repository.
- Do not infer approval, publication authorization, repository identity, or
  `rdy-to-implement` eligibility.
- Do not implement issues, create branches, change Projects, or modify pull
  requests, releases, milestones, or assignments.

## Completion report

Return `delivery-planning-complete` only when publication returns `published`
or `already-published`, the mapping is recorded in the approved plan, the
native hierarchy is verified, and all leaf and tracking labels are correct. In
autopilot mode, return `issue-plan-reviewed` after the shape session and
`planning-needs-decision` when a question needs the owner.
Report the package paths, approved plan path and revision, review report,
repository, publication verdict, identifier-to-URL mapping, and any residual
risks.

The next eligible command for a published implementation leaf is
[human-only] `/implementation-orchestrator` with the authoritative leaf issue and approved
product-package paths.
