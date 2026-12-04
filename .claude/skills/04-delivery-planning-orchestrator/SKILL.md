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
supplied artifacts before invoking Issue Shaper. The validator does not replace
human approval or review judgment. Return `delivery-planning-blocked` with the
missing evidence when an entry gate fails.

When `/product-workflow-orchestrator` invokes this skill in
consolidated-approval mode, accept the exact provisional package with Product
Reviewer `pass`. Defer product-package and issue-plan approval to one
consolidated gate immediately before publication.

Read `docs/contributing/issues-and-branches.md` and
`${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md` before coordinating
the workflow.

## Workflow

1. Invoke `/issue-shaper` with the approved PRD, specification, architecture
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
6. After issue-plan approval, invoke `/github-issue-publisher` in preview mode
   with the approved plan, passing review report, and supplied repository. Show
   the complete intended GitHub operation list.
7. Pause for explicit human authorization of that reported GitHub mutation.
   Do not treat approval of the plan as authorization to mutate GitHub.
8. After authorization, continue `/github-issue-publisher` with `--apply` for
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

1. Run GitHub Issue Publisher in preview mode before writing approval metadata
   or making an external mutation.
2. Return the issue plan, issue-review pass, and complete operation preview for
   inclusion in the consolidated review bundle.
3. Treat the human's explicit approval of that exact bundle as approval of the
   issue plan and authorization of that exact GitHub operation list.
4. After the human records the decision with `/approve` (Product Workflow
   Orchestrator step 8), validate the artifacts and confirm that the preview
   is unchanged.
5. Apply the authorized operations. Request a new consolidated decision if the
   preview changes.

Do not ask the user to start a separate Chapter 4 command between successful
steps. A pause for human approval or mutation authorization resumes this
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
native hierarchy is verified, and all leaf and tracking labels are correct.
Report the package paths, approved plan path and revision, review report,
repository, publication verdict, identifier-to-URL mapping, and any residual
risks. Append the required context report.

The next eligible command for a published implementation leaf is
`/implementation-orchestrator` with the authoritative leaf issue and approved
product-package paths.
