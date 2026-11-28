# Frozen product artifacts

A frozen PRD is an approved product baseline. Its frontmatter uses
`status: frozen` and records:

```yaml
frozen: true
frozen_by: <human decision-maker>
frozen_at: YYYY-MM-DD
freeze_reason: <concise reason>
```

For every downstream entry gate, `status: frozen` is human-approved status. It
does not mean that any downstream artifact is approved.

Downstream specification, architecture, planning, implementation, and review
work must treat its product scope, priorities, outcomes, and decisions as
fixed. A frozen PRD does not imply that its specification, architecture, issue
plan, or implementation is complete or approved.

Do not revise or restart a frozen PRD for wording, added detail, implementation
convenience, optional behavior, or a downstream design preference. Record such
items in the appropriate downstream artifact or backlog.

If evidence shows that a frozen PRD is contradictory, unsafe, impossible to
implement, or materially inconsistent with the product intent, stop the current
workflow. Report the exact evidence and request an explicit human decision to
unfreeze it. No skill may infer or perform an unfreeze. After explicit human
authorization, remove the four freeze fields, record the decision in the PRD,
and route it through Idea Shaper and the normal approval gates.
