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
- Frozen artifacts: `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`
- Small PRDs: `${CLAUDE_SKILL_DIR}/../shared/rules/small-prd.md`
- Domain language: `${CLAUDE_SKILL_DIR}/../shared/rules/domain-language.md`
- Autonomous decisions: `${CLAUDE_SKILL_DIR}/../shared/rules/autonomous-decisions.md`
- Lessons: `.claude/learning/lessons.md`

Read all canonical resources before shaping or writing an artifact. Use the
named templates as output contracts.

Draft first. Ask the human only for the problem, the users, the intended
outcome, and risky decisions under the autonomous-decision rule. Infer the
change factors and the rest of the PRD from the idea and the repository, and
decide the remaining open questions with the recommended choice. Record each
inferred factor and decision as `[AGENT-DECISION]` in the brief or PRD. Never
infer a lower workflow profile than the factors give.

Also read the frozen-artifact rule. If the input PRD has `frozen: true`, do not
revise it unless the human explicitly unfreezes it. A request to continue its
downstream work is not an unfreeze request.

## Workflow

Use these five stages. They are shaping stages, not five mandatory correction
loops. Move forward when the current stage has enough information; revisit a
stage only when new material evidence invalidates it.

### 1. Frame the change

- Restate the idea without adding a solution or unsupported fact.
- Identify the affected users and externally observable outcome.
- Ask only for missing material change factors: affected components,
  reversibility, blast radius, and data, security, privacy, deployment,
  infrastructure, or hardware effects.
- Run `assess_change.py` with every factor. Do not classify from intuition when
  required information is missing; no factors deliberately fail closed to
  `critical`.
- Show the recommended profile and minimum evidence contract. The human may
  escalate it. A reduction requires the human's name and rationale and must be
  validated with `--profile`, `--override-by`, and `--override-reason`.
  Use the human's GitHub login from `ELIMS_GATE_OWNERS`. An empty list or
  automation identity blocks the reduction. This check validates attribution
  only. Retain the human decision and complete the required approval gates.

### 2. Record the change brief

- After the human confirms the assessment inputs, write or update
  `docs/product/changes/<CHANGE-ID>/brief.md` from the change brief template.
- Record the exact policy version, decision, factors, selected profile,
  evidence contract, assumptions, and unknowns.
- Treat the brief as context, not approval or implementation authorization.

### 3. Decompose by product outcome

- Apply the small-PRD rule before asking detailed requirement questions.
- Map a broad idea into candidate product outcomes. For each candidate, show
  the user or stakeholder outcome, included boundary, excluded sibling
  outcomes, dependencies, and independent value.
- Do not split the idea merely into frontend, backend, database, testing,
  documentation, or other technical layers. A layer is a separate candidate
  only when it is independently valuable and can be prioritized, released, or
  withdrawn on its own.
- Recommend one candidate: the smallest outcome that delivers the core value
  and that the others depend on. When the candidates differ in user value, ask
  the human to confirm the choice (a scope decision); otherwise record it as
  `[AGENT-DECISION]`. Record siblings as excluded outcomes or future PRDs; do
  not silently discard them.

### 4. Shape the selected outcome

Organize the conversation and resulting description in these product layers:

1. problem, affected users, and intended value;
2. outcome, user journey, and observable behavior;
3. included scope, excluded scope, priorities, and sibling outcomes;
4. constraints, risks, dependencies, assumptions, and decisions;
5. success measures, rollout considerations, and open questions.

Ask one grouped message, with a recommendation for each question, only for
risky gaps. Decide the others with the recommended choice. Continue until
remaining open questions can be recorded without making the PRD misleading.
Keep confirmed facts, assumptions, agent decisions, and human decisions
distinct; never guess a risky business decision. Define and scenario-test ambiguous domain terms.
Update the shared product glossary only for a term used by multiple
capabilities.

Apply the size gate again. Split the candidate further if it fails. Use a size
exception only after the explicit human decision required by the small-PRD
rule.

### 5. Draft and hand off

- Propose a PRD identifier, title, and path under
  `docs/product/requirements/draft/`.
- Write or revise the selected PRD when no risky question is open. List its
  agent decisions in the PRD Decisions section.
- Complete the Size assessment section, set `status: draft`, link the change
  brief, and copy its policy version and selected profile without recomputing
  them. Do not set approval fields or move the document without explicit human
  approval.
- Report both artifact paths, the selected profile, evidence contract, sibling
  outcomes, unresolved questions, assumptions, size result, and the next gate:
  human PRD approval.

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

After explicit human approval, the next stage is [human-only] `/specification-shaper <approved-prd-path>`.
