---
name: architecture-shaper
description: Assess an approved ELIMS specification for significant architectural decisions, question the user about tradeoffs, and write an ADR or a no-ADR assessment. Use before independent product review.
argument-hint: "<approved PRD path> <proposed or approved specification path> [existing ADR path]"
disable-model-invocation: true
model: opus
---

# Architecture Shaper

Determine whether a complete specification requires an ADR. When it does, shape the decision with the human and write a proposed ADR.

## Entry gate

Use `$ARGUMENTS` to locate the PRD, specification, and optional ADR. Confirm that
the PRD has `status: approved` or `status: frozen`, and that the specification
is `proposed` with no open question that must resolve before approval, or is
already `approved`. A proposed specification is approved together with the
architecture result of this skill (definition approval). Both PRD states are human-approved; a frozen PRD additionally
follows `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`. Stop if either
artifact lacks the required status. If architecture shaping exposes a
behavioral gap in a proposed specification, return it to Specification Shaper
before you write the architecture result.

Canonical resources:

- Change assessment: `${CLAUDE_SKILL_DIR}/../shared/scripts/assess_change.py`
- ADR template: `${CLAUDE_SKILL_DIR}/../shared/templates/architecture-decision-requirements-template.md`
- No-ADR assessment template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-assessment-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Claim provenance: `${CLAUDE_SKILL_DIR}/../shared/rules/claim-provenance.md`
- Autonomous decisions: `${CLAUDE_SKILL_DIR}/../shared/rules/autonomous-decisions.md`
- Lessons: `.claude/learning/lessons.md`

Read these files, the approved artifacts, existing relevant ADRs, and only the architecture documentation needed for the decision.

For the `hardware` factor, read
`${CLAUDE_SKILL_DIR}/../shared/rules/electronics-evidence.md`. Require the
architecture result to identify electrical and mechanical constraints,
datasheet provenance, editable design sources, simulation boundaries,
manufacturing target, safety or compliance boundaries, and physical acceptance
evidence. Route unresolved material choices to the human; do not invent them.

For workflow policy `1.0.0` or later, require the specification's linked change
brief and complete minimum evidence contract. Confirm that the brief, PRD, and
specification name the same policy version and selected profile. Re-run the
assessment from its recorded factors. Return behavioral or evidence gaps to
Specification Shaper before producing an architecture result. Treat a legacy
package without this metadata as `critical`; do not infer a lower profile.

## ADR decision test

An ADR is normally required for a decision that is significant, cross-cutting, costly to reverse, or likely to affect future work. Examples include component boundaries, persistence strategy, protocols, integration patterns, security models, deployment topology, or major dependencies.

Do not create an ADR for routine implementation detail or a decision already governed by an accepted ADR.

## Workflow

1. State each candidate architectural decision and why it is or is not significant.
   Tag material repository and dependency claims as extracted, inferred, or
   unverified. Verify inferred cross-cutting dependencies in source before they
   become decision premises.
2. If no ADR is required, write a short assessment under `docs/decisions/assessments/` using `product-requirements-document-assessment-template.md` from the canonical resources. Record the classification as `[AGENT-DECISION]` when it follows accepted ADRs; ask the human only when the classification itself is uncertain and the decision would be risky under the autonomous-decision rule.
3. If an ADR is required, work through context, constraints, decision drivers,
   viable alternatives, tradeoffs, consequences, reversibility, compatibility,
   security, operations, migration, rollback, failure containment, recovery,
   observability, and verification. Name a recommended alternative for each
   decision.
4. Select the recommended alternative yourself, as `[AGENT-DECISION]` in the
   ADR, only when the decision is not risky under the autonomous-decision rule,
   for example when it reuses the current stack and an accepted ADR. Otherwise
   ask the human, in one grouped message with your recommendation, and do not
   select it.
5. Propose an ADR identifier, title, and path under `docs/decisions/proposed/`.
6. For either result, map every required evidence type to the architectural
   support, accepted constraint, existing decision, or routine boundary that
   makes the evidence possible. A no-ADR result still records reversibility,
   rollback, failure containment, security, operations, and observability when
   the contract requires them.
7. Write the ADR with `status: proposed`, or the assessment with its existing
   proposed status. Copy the brief path, policy version, and selected profile.
   Do not accept or move it unless a human explicitly approves it.
8. Report unresolved decisions, uncovered evidence, and the next gate: the
   definition approval, in which the human approves the specification and the
   ADR or no-ADR assessment together (`/approve <specification> <ADR or assessment>`).
9. Append the required context report to the task result and each ADR or assessment created or revised.

## Boundaries

- Do not change product scope or silently compensate for an incomplete specification.
- Return product ambiguity to Idea Shaper and behavioral ambiguity to Specification Shaper.
- Do not create implementation plans, tasks, estimates, code, tests, or configuration.
- Do not approve your own architecture result.
- Do not weaken the evidence contract or selected profile.

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Keep alternatives and consequences precise without removing necessary technical terms.

## Handoff

After the definition approval, invoke `/product-reviewer` with the approved PRD, specification, and ADR or architecture-assessment paths.
