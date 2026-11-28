# Small PRDs

Shape one independently valuable product outcome at a time. A PRD is small
enough to enter specification only when all of these statements are true:

- It has one primary product outcome and one coherent capability or journey.
- A product owner can prioritize, defer, release, or withdraw it independently
  of sibling outcomes.
- Its requirements do not bundle separate user outcomes, lifecycle stages, or
  operational capabilities merely because they share a component.
- It has at most 12 product requirements across all priorities and at most 8
  quality expectations.
- Its remaining open questions do not indicate another product outcome.
- Its dependencies on sibling PRDs are explicit and acyclic.

The numeric limits are a guardrail, not a reason to merge requirements or omit
necessary safety, security, privacy, accessibility, data-integrity, or
regulatory behavior. Split first by user outcome, journey, business capability,
rollout boundary, or independently valuable behavior. Do not split merely by
frontend, backend, database, test, or documentation layer.

Before drafting, map a broad idea into candidate PRDs. For each candidate, name
the outcome, included boundary, excluded sibling outcomes, dependencies, and
why it is independently valuable. Shape only one candidate per Idea Shaper run
unless the human explicitly requests multiple drafts.

A PRD above either numeric limit may proceed only when the human explicitly
approves a size exception after seeing the proposed decomposition. Record the
exception, rationale, rejected split, decision maker, and date in the PRD's
Size assessment and Product decisions sections. An exception does not waive
the other size criteria.
