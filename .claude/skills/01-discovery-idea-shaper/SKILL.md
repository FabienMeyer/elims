---
name: idea-shaper
description: Decompose a broad ELIMS idea into small, independently valuable product outcomes, then question the user and write or revise one focused Markdown PRD. Use before specification or architecture work.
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

- PRD template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Frozen artifacts: `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`
- Small PRDs: `${CLAUDE_SKILL_DIR}/../shared/rules/small-prd.md`
- Domain language: `${CLAUDE_SKILL_DIR}/../shared/rules/domain-language.md`

Read all canonical resources before shaping or writing a PRD. Use the named PRD template as the output contract.

Also read the frozen-artifact rule. If the input PRD has `frozen: true`, do not
revise it unless the human explicitly unfreezes it. A request to continue its
downstream work is not an unfreeze request.

## Workflow

1. Restate the idea without adding a solution or unsupported fact.
2. Apply the small-PRD rule. Map the idea into candidate product outcomes before
   asking detailed requirement questions. Show the proposed split, boundaries,
   value, and dependencies to the user.
3. Ask the user to confirm the decomposition and select one candidate. Do not
   silently discard sibling outcomes; record them as excluded or future PRDs.
4. Question the user only about material gaps in the selected outcome: its
   problem, users, value, boundaries, priorities, journey, constraints, risks,
   dependencies, and success measures.
5. Ask concise groups of related questions. Continue until remaining open
   questions can be recorded without making the PRD misleading.
6. Keep confirmed facts, assumptions, and decisions distinct. Never resolve a
   missing business decision by guessing.
7. Define and scenario-test ambiguous domain terms. Complete the PRD's Terms
   and domain language section; update the shared product glossary only for a
   term used by multiple capabilities.
8. Apply the size gate again. Split the candidate further if it fails. Use a
   size exception only after the explicit human decision required by the rule.
9. Propose a PRD identifier, title, and path under
   `docs/product/requirements/draft/`.
10. Write or revise the selected PRD only after the user confirms that the
   current answers are sufficient for a draft.
11. Complete the Size assessment section. Set `status: draft`. Do not set
    approval fields or move the document unless a human explicitly approves it.
12. Report the path, sibling outcomes, unresolved questions, assumptions, size
    result, and the next gate: human PRD approval.
13. Append the required context report to the task result and each PRD created
    or revised.

## Boundaries

- Define why and what the product must achieve. Do not design architecture, APIs, schemas, migrations, or implementation tasks.
- Product requirements must be atomic, uniquely identified, outcome-oriented, and free of hidden implementation choices.
- Do not combine independently valuable outcomes to reduce the number of PRDs.
- Do not create all candidate PRDs automatically. Shape the selected candidate
  and preserve the others as an explicit decomposition for later runs.
- Do not create a specification or ADR.
- Do not approve your own PRD or imply that PRD approval authorizes implementation.

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Preserve the user's meaning. Report the language as STE-assisted, not certified ASD-STE100 compliance.

## Handoff

After explicit human approval, the next stage is `/specification-shaper <approved-prd-path>`.
