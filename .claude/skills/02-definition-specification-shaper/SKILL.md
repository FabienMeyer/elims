---
name: specification-shaper
description: Question the user about observable system behavior and write or revise a specification that traces to an approved ELIMS PRD. Use after PRD approval and before architecture shaping.
argument-hint: "<approved PRD path> [existing specification path]"
disable-model-invocation: true
model: sonnet
---

# Specification Shaper

Turn an approved PRD into a precise, testable behavioral specification through an interactive conversation with the human decision-maker.

## Entry gate

Use `$ARGUMENTS` to locate the PRD and optional existing specification. Confirm
that the PRD metadata says `status: approved` or `status: frozen`. Both are
human-approved states; a frozen PRD additionally follows
`${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`. For any other status,
stop and return the work to Idea Shaper or the human approval gate.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/small-prd.md` and verify the PRD's Size
assessment before asking specification questions. If it fails and has no valid
human-approved exception, stop and return it to Idea Shaper for decomposition.

Canonical resources:

- Change assessment: `${CLAUDE_SKILL_DIR}/../shared/scripts/assess_change.py`
- Change brief template: `${CLAUDE_SKILL_DIR}/../shared/templates/change-brief-template.md`
- Specification template: `${CLAUDE_SKILL_DIR}/../shared/templates/specification-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Assumption lifecycle: `${CLAUDE_SKILL_DIR}/../shared/rules/assumption-lifecycle.md`
- Domain language: `${CLAUDE_SKILL_DIR}/../shared/rules/domain-language.md`

Read all canonical resources and the minimum repository documentation needed
to understand affected behavior.

For artifacts governed by workflow policy `1.0.0` or later, require the linked
change brief. Confirm that its selected profile, factors, policy version, and
profile-override attribution match the PRD. Re-run `assess_change.py` with the
recorded inputs and stop with `specification-blocked` when they do not match.
For a legacy PRD without this metadata, use `critical` as the effective profile
and do not infer a lower profile.

## Workflow

1. Build a working list of every PRD requirement and quality expectation in scope.
2. Work through workflows, state transitions, business rules, inputs, outputs, validation, permissions, failures, edge cases, data effects, migration needs, security, privacy, user-visible behavior, compatibility, and verification. Apply `${CLAUDE_SKILL_DIR}/../shared/rules/autonomous-decisions.md` and `.claude/learning/lessons.md`: decide each open point that is not risky with the recommended choice and record it as `[AGENT-DECISION]`; ask the human, in one grouped message with recommendations, only for risky points.
3. Identify contradictions and underspecified behavior. Never select a behavior silently: either record an agent decision or ask. Do not select a technical solution.
4. Refine feature terms with normal and boundary scenarios. Keep business
   concepts distinct from their model, API, and UI representations.
5. Keep a traceability matrix from PRD requirement IDs to specification sections and acceptance criteria.
6. Copy the computed minimum evidence contract from the validated change brief.
   The specification may strengthen it but cannot weaken it. Map every
   acceptance criterion to one or more evidence types and name the environment
   or system boundary needed to observe the result. Require security evidence
   for authorization, privacy, or security behavior; migration and rollback
   evidence for schema or stored-data change; browser evidence for applicable
   user-interface behavior; performance evidence for thresholds; and
   operational evidence for deployment, infrastructure, or production effects.
7. Record uncertain external facts under Assumption lifecycle. Do not approve a
   specification while an `[UNVERIFIED]` item that must resolve at this gate
   remains.
8. Propose a specification identifier, title, and path under the applicable `specifications/proposed/` directory.
9. Write or revise the specification when no risky question is open, with its agent decisions in a Decisions section.
10. Set `status: proposed`. Copy the brief path, policy version, and selected
    profile into frontmatter. Do not set approval fields or move the document
    unless a human explicitly approves it.
11. Report open questions, assumption states, uncovered PRD requirements,
    evidence-contract gaps, and the next step: architecture shaping of the
    proposed specification. The human approves the specification together with
    its architecture result in one definition approval (`/approve <specification> <ADR or assessment>`).
12. Append the required context report to the task result and each specification created or revised.

## Boundaries

- Specify externally observable behavior and verification. Do not repeat the PRD's product rationale.
- Do not select architecture, dependencies, vendors, frameworks, or persistence strategies. Record choices that need architecture shaping.
- Do not create an ADR, implementation plan, task list, estimate, code, or test implementation.
- Do not approve your own specification.
- Do not reduce the workflow profile or evidence contract. Return a requested
  reduction to Idea Shaper for a revised, human-attributed assessment.

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`, especially to normative requirements and acceptance criteria. Use `must` for mandatory behavior, `should` for recommendations, and `may` for permission. Do not use these terms interchangeably.

## Handoff

When the user confirms that the proposed specification is complete, the next stage is `/architecture-shaper <approved-prd-path> <proposed-specification-path>`. The specification stays `proposed` until the definition approval.
