---
name: product-workflow-orchestrator
description: Continue an ELIMS PRD draft through specification, architecture, independent product review, and one consolidated human definition approval; the planning workflow publishes the issues.
argument-hint: "<PRD path> <owner/repository>"
disable-model-invocation: true
model: sonnet
---

# Product Workflow Orchestrator

Turn one review-ready PRD into a human-approved, independently reviewed
definition package without intermediate human approval gates. The ELIMS planning workflow publishes the issues after the
package reaches `main`. Coordinate the
specialist skills; do not shape, review, approve, publish, or implement work
directly.

## Entry gate

Use `$ARGUMENTS` to locate the review-ready PRD and exact GitHub repository.
Require a complete PRD draft produced by Idea Shaper, no unresolved question
that prevents specification, a passing size assessment, and an exact
`owner/repository` publication target. A size exception still requires an
explicit human decision because it changes the permitted product scope.

Run `${CLAUDE_SKILL_DIR}/../shared/scripts/validate_workflow.py` against the PRD.
Read the shared frozen-artifact, review-convergence, and autonomous-decisions
rules, and `.claude/learning/lessons.md`.
Return `product-workflow-blocked` with missing evidence when an entry gate fails.

## Workflow record

Create or reuse `docs/product/workflows/<PRD-ID>/workflow.md` from
`${CLAUDE_SKILL_DIR}/../shared/templates/product-workflow-record-template.md`.
Use the PRD identifier exactly for `<PRD-ID>`. This record is the control plane
for the workflow; authoritative artifacts stay in their canonical directories.

Update the record after each artifact write, review verdict, correction cycle,
preview, approval, and publication attempt. Record artifact paths and revisions,
open decisions, the last completed phase, the next action, and any blocking
condition. Before resuming, verify every recorded path and revision instead of
trusting stale state. Do not copy full artifact content into the record.

## Workflow

Respect human-only skills throughout, including revisions. Never dispatch
them from the model. If a required result is missing or stale, record the
pending step, return `product-workflow-blocked` and identify the command
and inputs for the human. Resume only with verified matching results.
Starting a skill supplies no artifact approval.

1. Require the result of a human-started [human-only] `/specification-shaper` session
   in orchestrated provisional mode. Let it ask
   only for risky behavioral decisions, decide the others with the recommended
   choice, and write the proposed specification. Do not request artifact
   approval.
2. Require the result of a human-started [human-only] `/architecture-shaper` session
   in orchestrated provisional mode. Let it write
   a proposed ADR or no-ADR assessment after any required human decisions. Do
   not request artifact approval.
3. Invoke `/product-reviewer` in a fresh context and provisional-review mode
   with the exact PRD, specification, and architecture result.
4. Route revision or restart verdicts to the responsible shaper. Repeat every
   invalidated downstream phase and independent review without intermediate
   artifact approval. Apply the shared review-convergence rule and its
   five-round limit; record the round count in the workflow record.
5. After Product Reviewer `pass`, present one consolidated review bundle: the
   PRD, specification, architecture result, product-review pass, and one list
   of every `[AGENT-DECISION]` in these artifacts. When the human overturns a
   decision, apply the autonomous-decision rule's override steps and write the
   `override` observations to `.claude/learning/observations/<PRD-ID>.jsonl`,
   one JSON object per line.
6. Pause for one explicit human decision that approves that bundle.
7. Ask the human to record the decision with `/approve`: the PRD first when it
   is still a draft, then the specification and architecture result in one
   call. `/approve` writes the approval metadata and moves each artifact. Do
   not write approval metadata or move artifacts yourself. Run the workflow
   validator and confirm that content and paths still identify the exact
   reviewed revisions.
8. Tell the human to merge the approved package to `main`. The ELIMS planning
   workflow then shapes, reviews, approves by policy, and publishes the issue
   plan, and the label-wave and delivery workflows take over. Do not plan or
   publish issues in this session unless the human asks for a local planning
   run; then hand over to [human-only] `/delivery-planning-orchestrator`.

Write the consolidated bundle identity and the human decision to the workflow
record. A record entry is evidence of a decision only when it includes the
human, time, and exact revisions.

Outside human-only steps and the consolidated approval gate, continue automatically. Questions that resolve material content decisions are not approval
gates; answer them during shaping and continue the same workflow.

## Existing artifacts and restart behavior

Reuse an exact proposed or approved artifact when its identity and traceability
match. Never create a duplicate merely because this is a new session.

- Skip Product Reviewer only when a passing report covers the exact current
  revisions of all three product artifacts.
- Reuse consolidated approval only when its evidence covers the exact artifact
  revisions and review reports.
- Leave an existing issue plan to the planning workflow, or to Delivery
  Planning Orchestrator when the human asks for a local run.
- Never infer the consolidated decision from completeness, filenames,
  individual artifact approvals, or an earlier revision's approval.

## Boundaries

- Specialist shapers own their artifacts and questions.
- Product Reviewer and Issue Reviewer remain independent and read-only.
- Only GitHub Issue Publisher may mutate GitHub, in the planning workflow or in
  a local run that the human authorizes.
- Do not infer approval, choose risky decisions, unfreeze artifacts, publish
  issues, add labels, create branches, or implement work.

## Completion report

Return `product-workflow-complete` after the recorded definition approval.
Report the approved artifacts, review reports, and the merge that starts the
planning workflow.

The next eligible command for a published implementation leaf is
[human-only] `/implementation-orchestrator`.
