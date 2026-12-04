---
name: product-workflow-orchestrator
description: Continue an ELIMS PRD draft through specification, architecture, independent reviews, one consolidated human approval, and authorized GitHub publication.
argument-hint: "<PRD path> <owner/repository>"
disable-model-invocation: true
model: sonnet
---

# Product Workflow Orchestrator

Turn one review-ready PRD into verified, published implementation issues without
manual command handoffs or intermediate human approval gates. Coordinate the
specialist skills; do not shape, review, approve, publish, or implement work
directly.

## Entry gate

Use `$ARGUMENTS` to locate the review-ready PRD and exact GitHub repository.
Require a complete PRD draft produced by Idea Shaper, no unresolved question
that prevents specification, a passing size assessment, and an exact
`owner/repository` publication target. A size exception still requires an
explicit human decision because it changes the permitted product scope.

Run `${CLAUDE_SKILL_DIR}/../shared/scripts/validate_workflow.py` against the PRD.
Read the shared context-reporting, frozen-artifact, and review-convergence rules.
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

1. Invoke `/specification-shaper` in orchestrated provisional mode. Let it ask
   only for unresolved material behavioral decisions and write the proposed
   specification. Do not request artifact approval.
2. Invoke `/architecture-shaper` in orchestrated provisional mode. Let it write
   a proposed ADR or no-ADR assessment after any required human decisions. Do
   not request artifact approval.
3. Invoke `/product-reviewer` in a fresh context and provisional-review mode
   with the exact PRD, specification, and architecture result.
4. Route revision or restart verdicts to the responsible shaper. Repeat every
   invalidated downstream phase and independent review without intermediate
   artifact approval. Apply the shared review-convergence rule.
5. After Product Reviewer `pass`, invoke `/delivery-planning-orchestrator` in
   consolidated-approval mode. Let it shape and independently review the issue
   plan and generate the complete GitHub publication preview.
6. Present one consolidated review bundle immediately before publication: the
   PRD, specification, architecture result, product-review pass, issue plan,
   issue-review pass, target repository, and exact GitHub operation list.
7. Pause for one explicit human decision that approves the complete artifact
   bundle and authorizes that exact operation list in that repository.
8. Ask the human to record the decision with `/approve`: the PRD first when it
   is still a draft, then the specification, architecture result, and issue
   plan in one call. `/approve` writes the approval metadata and moves each
   artifact to its approved or accepted location. Do not write approval
   metadata or move artifacts yourself. Run the workflow validator and confirm
   that content and paths still identify the exact reviewed revisions.
9. Continue GitHub Issue Publisher with `--apply`. If approval recording or an
   external change alters the preview, present the changed bundle and operation
   list for a new consolidated decision.
10. Require verified publication and record the local-to-GitHub mapping.

Write the consolidated bundle identity, human decision, operation preview, and
publication mapping to the workflow record. A record entry is evidence of a
decision only when it includes the human, time, exact revisions, repository,
and preview identity.

Apart from `/approve` at the consolidated gate, do not ask the user to invoke
another workflow command between successful steps. Questions that resolve material content decisions are not approval
gates; answer them during shaping and continue the same workflow.

## Existing artifacts and restart behavior

Reuse an exact proposed or approved artifact when its identity and traceability
match. Never create a duplicate merely because this is a new session.

- Skip Product Reviewer only when a passing report covers the exact current
  revisions of all three product artifacts.
- Reuse consolidated approval only when its evidence covers the exact artifact
  revisions, review reports, target repository, and publication operation list.
- Delegate an existing issue plan to Delivery Planning Orchestrator for review
  or publication recovery instead of reshaping it.
- Never infer the consolidated decision from completeness, filenames,
  individual artifact approvals, or an earlier revision's approval.

## Boundaries

- Specialist shapers own their artifacts and questions.
- Product Reviewer and Issue Reviewer remain independent and read-only.
- Only GitHub Issue Publisher may mutate GitHub, after preview and the
  consolidated authorization.
- Do not infer approval, choose unresolved decisions, unfreeze artifacts,
  publish issues, add labels, create branches, or implement work.

## Completion report

Return `product-workflow-complete` only after verified publication and local
mapping. Report the approved artifacts, review reports, issue plan, repository,
publication verdict, identifier-to-URL mapping, and required context report.

The next eligible command for a published implementation leaf is
`/implementation-orchestrator`.
