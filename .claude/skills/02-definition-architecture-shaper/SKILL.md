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

- ADR template: `${CLAUDE_SKILL_DIR}/../shared/templates/architecture-decision-requirements-template.md`
- No-ADR assessment template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-assessment-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Claim provenance: `${CLAUDE_SKILL_DIR}/../shared/rules/claim-provenance.md`

Read these files, the approved artifacts, existing relevant ADRs, and only the architecture documentation needed for the decision.

## ADR decision test

An ADR is normally required for a decision that is significant, cross-cutting, costly to reverse, or likely to affect future work. Examples include component boundaries, persistence strategy, protocols, integration patterns, security models, deployment topology, or major dependencies.

Do not create an ADR for routine implementation detail or a decision already governed by an accepted ADR.

## Workflow

1. State each candidate architectural decision and why it is or is not significant.
   Tag material repository and dependency claims as extracted, inferred, or
   unverified. Verify inferred cross-cutting dependencies in source before they
   become decision premises.
2. If no ADR is required, question the user about any uncertain classification. After confirmation, write a short assessment under `docs/decisions/assessments/` using `product-requirements-document-assessment-template.md` from the canonical resources.
3. If an ADR is required, question the user about context, constraints, decision drivers, viable alternatives, tradeoffs, consequences, reversibility, compatibility, security, operations, migration, and verification.
4. Do not select an alternative when the human has not made the material decision.
5. Propose an ADR identifier, title, and path under `docs/decisions/proposed/`.
6. Write the ADR with `status: proposed`. Do not accept it or move it unless a human explicitly approves it.
7. Report unresolved decisions and the next gate: the definition approval, in which the human approves the specification and the ADR or no-ADR assessment together (`/approve <specification> <ADR or assessment>`).
8. Append the required context report to the task result and each ADR or assessment created or revised.

## Boundaries

- Do not change product scope or silently compensate for an incomplete specification.
- Return product ambiguity to Idea Shaper and behavioral ambiguity to Specification Shaper.
- Do not create implementation plans, tasks, estimates, code, tests, or configuration.
- Do not approve your own architecture result.

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Keep alternatives and consequences precise without removing necessary technical terms.

## Handoff

After the definition approval, invoke `/product-reviewer` with the approved PRD, specification, and ADR or architecture-assessment paths.
