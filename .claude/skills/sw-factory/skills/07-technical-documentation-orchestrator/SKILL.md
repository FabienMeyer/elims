---
name: technical-documentation-orchestrator
description: Coordinate reader-facing technical documentation and independent documentation review for one verified and agent-validated ELIMS leaf issue.
argument-hint: "<leaf> <PRD> <specification> <architecture result> <Chapter 6 report> [traceability matrix]"
disable-model-invocation: true
model: haiku
effort: low
---

# Technical Documentation Orchestrator

Run Chapter 7 after Chapter 6 passes. Own documentation scope, independent
review loops, traceability, and the handoff to human acceptance.

## Entry gate

Require approved source artifacts, the final implementation state, Chapter 6
`verified-and-agent-validated` for that exact diff, a traceability matrix, and
the draft pull request when one is used. Chapter 6
`verification-and-validation-escalated` also counts when the caller names the
`ISSUE-<number>-limitations.json` file in which the human accepted the
limitations. Return `documentation-blocked` when a
gate or required documentation environment is unavailable.

Require the policy version, approved workflow profile, change factors, Chapter
6 anchor, and implementation file list. Use
`../shared/templates/documentation-evidence-receipt-template.json` to write the
receipt requested by the caller. Run
`${CLAUDE_SKILL_DIR}/../shared/scripts/assess_documentation.py`; missing,
malformed, stale, incomplete, or non-independent evidence fails closed.

Documentation needed for technical operation—schemas, inline help,
configuration definitions, migrations, and generated interfaces—belongs to
implementation and must already exist. Chapter 7 produces and reviews the
complete reader-facing documentation set.

## Read-only review gate

For each documentation or drift review, follow the isolated checkout procedure in
`${CLAUDE_SKILL_DIR}/../shared/rules/review-anchor.md`. Before accepting
the verdict, run this command from the reviewer's checkout using the
trusted runner copy of the script and the commit saved before delegation.

```bash
python -I "$TRUSTED_SCRIPTS/review_anchor.py" --base "$REVIEW_BASE" --review-start "$REVIEW_START"
```

Block on a missing checkout, failed check, or anchor mismatch. Discard
the verdict and repeat the review in a fresh checkout after correction.

## Workflow

1. Derive the required audiences and deliverables from the approved artifacts,
   implementation effects, and repository documentation structure.
2. Invoke `/technical-writer` with the final implementation and matrix.
3. Invoke `/documentation-reviewer` in a fresh, read-only context.
4. Route `findings` to a new writer context, then repeat independent review.
5. If documentation exposes incorrect or undocumented product behavior, route
   it to the responsible earlier chapter rather than documenting the defect.
6. Add documentation evidence to every applicable matrix row.
7. Record the implementation and final documentation anchors, exact
   implementation and documentation file lists, audience/deliverable coverage,
   distinct writer and reviewer identities, and validation commands in the
   documentation receipt. A `not-applicable` result requires no inferred
   deliverable, no documentation diff, and criterion-level rationale.
8. Confirm the documentation changes belong to the existing draft pull
   request and correspond to the verified implementation diff. Compute the
   final review anchor (`${CLAUDE_SKILL_DIR}/../shared/rules/review-anchor.md`) and
   confirm that `git diff --name-only <Chapter 6 tree> <final tree>` lists
   only documentation files. Report both anchors.

## Completion report

Return `documentation-complete` only when `/technical-writer` returns
`documented` or justified `not-applicable` and `/documentation-reviewer`
returns `pass` for the final documentation diff. Report deliverables,
criterion mappings, review findings and resolutions, commands and examples
tested, limitations, residual risks, receipt path, inferred deliverables, and
assessment action.

The next eligible command is [human-only] `/human-acceptance-orchestrator`.

Do not change product behavior, mark the pull request ready, merge, deploy,
close issues, or claim human acceptance.
