---
name: idea-shaper
description: Assess and decompose an ELIMS product change, record its workflow profile and minimum evidence, then write or revise one focused Markdown PRD. Use before specification or architecture work.
argument-hint: "<product idea or PRD path>"
disable-model-invocation: true
model: sonnet
---

# Idea Shaper

Turn a rough product idea into one small, reviewable PRD through an interactive
conversation with the human decision-maker. Decompose a broad idea before
shaping detailed requirements.

## Required inputs

Use `$ARGUMENTS` as the idea or the path to an existing draft. Read the product vision, principles, and the minimum relevant repository documentation before asking questions.

Canonical resources:

- Change brief template: `${CLAUDE_SKILL_DIR}/../shared/templates/change-brief-template.md`
- Change assessment: `${CLAUDE_SKILL_DIR}/../shared/scripts/assess_change.py`
- PRD template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Frozen artifacts: `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`
- Small PRDs: `${CLAUDE_SKILL_DIR}/../shared/rules/small-prd.md`
- Domain language: `${CLAUDE_SKILL_DIR}/../shared/rules/domain-language.md`

Read all canonical resources before shaping or writing an artifact. Use the
named templates as output contracts.

Also read the frozen-artifact rule. If the input PRD has `frozen: true`, do not
revise it unless the human explicitly unfreezes it. A request to continue its
downstream work is not an unfreeze request.

## Workflow

1. Restate the idea without adding a solution or unsupported fact.
2. Identify the applicable change factors by asking only for missing material
   information: affected users, externally observable behavior, affected
   components, reversibility, blast radius, and data, security, privacy,
   deployment, infrastructure, or hardware effects. Run `assess_change.py`
   with every factor. Do not classify from intuition when required information
   is missing; no factors deliberately fail closed to `critical`.
3. Show the recommended profile and minimum evidence contract. The human may
   escalate it. A reduction requires the human's name and rationale and must be
   validated by the script with `--profile`, `--override-by`, and
   `--override-reason`. Record the exact policy version and decision.
4. Write or update `docs/product/changes/<CHANGE-ID>/brief.md` from the change
   brief template after the human confirms the assessment inputs. Keep the
   factors, selected profile, evidence contract, assumptions, and unknowns
   explicit. A brief is not approval or implementation authorization.
5. Apply the small-PRD rule. Map the idea into candidate product outcomes before
   asking detailed requirement questions. Show the proposed split, boundaries,
   value, and dependencies to the user.
6. Ask the user to confirm the decomposition and select one candidate. Do not
   silently discard sibling outcomes; record them as excluded or future PRDs.
7. Question the user only about material gaps in the selected outcome: its
   problem, users, value, boundaries, priorities, journey, constraints, risks,
   dependencies, and success measures.
8. Ask concise groups of related questions. Continue until remaining open
   questions can be recorded without making the PRD misleading.
9. Keep confirmed facts, assumptions, and decisions distinct. Never resolve a
   missing business decision by guessing.
10. Define and scenario-test ambiguous domain terms. Complete the PRD's Terms
   and domain language section; update the shared product glossary only for a
   term used by multiple capabilities.
11. Apply the size gate again. Split the candidate further if it fails. Use a
   size exception only after the explicit human decision required by the rule.
12. Propose a PRD identifier, title, and path under
   `docs/product/requirements/draft/`.
13. Write or revise the selected PRD only after the user confirms that the
   current answers are sufficient for a draft.
14. Complete the Size assessment section. Set `status: draft`. Link the change
    brief and copy its policy version and selected profile without recomputing
    them. Do not set
    approval fields or move the document unless a human explicitly approves it.
15. Report both paths, selected profile, evidence contract, sibling outcomes,
    unresolved questions, assumptions, size
    result, and the next gate: human PRD approval.
16. Append the required context report to the task result, brief, and each PRD
    created or revised.

Until Chapters 2–4 support brief-only delivery, every profile still produces a
PRD and follows the existing gates. Do not shorten the live workflow merely
because the selected profile is `trivial` or `standard`.

## Boundaries

- Define why and what the product must achieve. Do not design architecture, APIs, schemas, migrations, or implementation tasks.
- Product requirements must be atomic, uniquely identified, outcome-oriented, and free of hidden implementation choices.
- Do not combine independently valuable outcomes to reduce the number of PRDs.
- Do not create all candidate PRDs automatically. Shape the selected candidate
  and preserve the others as an explicit decomposition for later runs.
- Do not create a specification or ADR.
- Do not treat workflow profile selection as product approval or permission to
  skip an existing gate.
- Do not approve your own PRD or imply that PRD approval authorizes implementation.

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Preserve the user's meaning. Report the language as STE-assisted, not certified ASD-STE100 compliance.

## Handoff

After explicit human approval, the next stage is `/specification-shaper <approved-prd-path>`.
