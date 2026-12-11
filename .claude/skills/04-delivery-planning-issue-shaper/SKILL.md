---
name: issue-shaper
description: Question the user about delivery boundaries and turn an approved ELIMS product package into a traceable hierarchy of small tracking and implementation issues. Use only after independent product review and final human approval.
argument-hint: "<approved PRD path> <approved specification path> <approved ADR or assessment path> [review report path]"
disable-model-invocation: true
model: sonnet
---

# Issue Shaper

Turn a final-approved product package into a reviewable issue hierarchy. Do not implement the work.

## Entry gate

Use `$ARGUMENTS` to locate the PRD, specification, architecture result, and optional product-review report.

Before planning issues, confirm that:

1. The PRD, specification, and ADR or no-ADR assessment have human-approved status.
2. Product Reviewer returned `pass` after its most recent review.
3. A human gave final approval to the complete product package.

If evidence is missing, stop with `issue-planning-blocked` and identify the missing gate. Do not infer approval from document completeness.

## Canonical resources

- Issue-plan template: `${CLAUDE_SKILL_DIR}/../shared/templates/issue-plan-template.md`
- Workflow policy: `${CLAUDE_SKILL_DIR}/../shared/rules/workflow-policy.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Assumption lifecycle: `${CLAUDE_SKILL_DIR}/../shared/rules/assumption-lifecycle.md`
- Frozen artifacts: `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`
- Issue, label, and branch conventions: `docs/contributing/issues-and-branches.md`

Read all canonical resources and approved input artifacts before questioning the user.

Apply the frozen-artifact rule. A planning concern does not reopen a frozen PRD.
If the concern meets the rule's exceptional threshold, stop and request an
explicit human unfreeze decision.

## Workflow

1. Build a list of every approved specification acceptance criterion and
   required evidence-contract outcome. Confirm that the product-review pass
   covers the exact policy version, workflow profile, and contract.
2. Question the user about delivery boundaries, sequencing constraints, release constraints, ownership boundaries, migration order, rollout needs, and issue-tracker conventions that materially affect decomposition.
3. Propose one main tracking issue for the approved product outcome. The main issue must not contain implementation work.
4. Decompose the work into vertical, independently verifiable leaf issues. Add a tracking child only when its work must be decomposed into a second level of leaf issues.
5. Map every acceptance criterion to one primary leaf issue. Record supporting issues where necessary. Report duplicates and uncovered criteria.
6. Identify dependencies and order constraints. Do not create dependency cycles.
   Separately identify exclusive repository-relative resources and external
   boundaries for every leaf. Put them in `Parallel ownership`; overlapping
   leaves must not enter the same label wave. Use `unknown` until ownership is
   resolved, which deliberately serializes the wave.
7. Carry each unresolved `[UNVERIFIED]` or `[ACCEPTED-RISK]` item into the leaf
   that owns its verification, mitigation, or reassessment. Do not use an issue
   plan to accept a new risk implicitly.
8. Apply the size gate to every leaf issue. Split any issue that fails before presenting the plan.
9. Declare exactly one `workflow:<profile>` label and one risk label on every
   leaf. Give each leaf only the change factors of the approved change brief
   that its own scope touches (a documentation leaf of a security change is
   not itself a security change), plus any stricter factor that its own scope
   introduces. Derive the leaf profile with `recommend_profile` from those
   factors and choose the risk from them. Record the factors in the leaf body
   as `- **Change factors:** ...`. The package profile still governs the
   feature acceptance of the whole plan, so a lighter leaf profile does not
   remove the human gate. Declare `rdy-to-implement` as a planned label on every
   implementation leaf intended for publication. Leave it off tracking-only,
   blocked, and unresolved issues. A planned label in the local plan does not
   make a leaf eligible; eligibility begins only when
   `/github-issue-publisher` applies the label to the authoritative GitHub
   issue after Issue Reviewer `pass` and explicit human approval.
   Apply the canonical title and label conventions to every issue.
10. Write the proposed plan under `docs/product/issues/proposed/` from `issue-plan-template.md` after the user confirms the decomposition is ready for a draft.
11. Present the hierarchy, traceability matrix, dependencies, labels, and all issue bodies for review.
12. Invoke `/issue-reviewer` in a fresh context with the proposed issue plan, approved specification, and ADR or architecture-assessment paths.
13. Resolve required `revise-issue-plan` findings and repeat independent review until it passes. Follow-up and optional findings do not force another cycle; keep the follow-up blocks in the result. Route material source-artifact findings to the identified shaper.
14. Record the label waves: the `Dependency order` table must name every leaf
    and its `ISSUE-NNN` dependencies (or `None`), because the label-wave
    workflow reads it. State in the plan that the human approval of the plan
    authorizes every label wave: when all dependencies of a leaf close as
    completed, the label-wave workflow adds `rdy-to-implement` without a
    further approval.
15. Present the passing review report and proposed plan for human approval
    (`/approve <issue plan>`).
16. After explicit human approval, give the user the command `/github-issue-publisher <approved-plan> <passing-review-report> <owner/repository>` to publish the approved hierarchy. Include the verified repository identity.
17. Record the returned local-identifier-to-GitHub-URL mapping in the issue plan. For `partial` or `blocked`, stop and present the exact reconciliation or authorization required; do not continue to implementation.
18. Append the required context report to the task result and each issue plan created or revised.

## Hierarchy rules

Use no more than two levels below the main issue:

```text
Main issue — tracking only
|-- Leaf implementation issue
|-- Child tracking issue
|   |-- Leaf implementation issue
|   `-- Leaf implementation issue
`-- Leaf implementation issue
```

- A non-leaf issue is tracking-only and closes when all its children close.
- A leaf issue contains implementation and verification work.
- Do not create sub-issues merely to separate frontend, backend, database, tests, or documentation when those parts cannot deliver value independently.
- Prefer vertical slices that produce observable behavior.
- Use checklists inside a leaf issue for small internal steps. Do not create sub-issues for trivial tasks.

## Leaf issue size gate

A leaf issue passes only when all statements are true:

- It produces one clear outcome.
- It maps to a small, explicit set of acceptance criteria.
- It can be completed in one focused pull request under normal conditions.
- It can be verified independently.
- It has no unresolved product, behavioral, or architectural decision.
- It has one clear ownership boundary.
- It does not combine unrelated components or migration stages.
- It can be reverted or deferred without invalidating unrelated completed issues.

If a leaf fails a statement, split it by user journey, business rule, state transition, failure mode, migration stage, or independently releasable capability. Do not split only by technical layer unless the layer is independently deliverable.

## Issue content

Every leaf issue must include:

- Outcome and value.
- Parent issue.
- PRD requirements and specification acceptance criteria addressed.
- Included and excluded scope.
- Dependencies.
- Implementation constraints from accepted ADRs.
- Observable completion criteria.
- Verification evidence required.
- Workflow profile, risk, and applicable evidence-contract fields.
- Exclusive resources or external boundaries used to schedule parallel waves.
- Retry budget and the human gate, if any.
- Expected delivery-receipt path.
- Planned labels. Use `rdy-to-implement` for implementation leaves intended to become eligible after review, human approval, and verified GitHub publication. Never use it for tracking issues.
- Documentation, migration, security, privacy, and rollout effects when applicable.

Do not copy the entire PRD or specification into an issue. Use stable identifiers and links.

## Boundaries

- Do not reopen approved product or architecture decisions during decomposition. If decomposition exposes a real contradiction or missing decision, stop and route the package back to the appropriate shaper and Product Reviewer.
- Do not estimate duration unless the user explicitly requests estimation and supplies the team's estimation method.
- Do not assign people, priorities, milestones, or releases without human input.
- Do not write code, modify implementation files, approve the issue plan, or start implementation. GitHub publication is permitted only through `/github-issue-publisher` after the review and human-approval gates pass.
- Do not lower the approved package profile. A leaf profile follows the
  factors of the leaf's own scope; it may be lighter than the package profile
  only when the leaf touches none of the stricter package factors, and it is
  stricter when the leaf's scope introduces a stricter factor.
- In autopilot mode (the prompt names it), take the recommended option for
  every reversible delivery decision inside the approved package instead of
  questioning the user, record each one in `Agent decisions`, and keep a
  question only for scope, behavior, new risk, missing external facts, or a
  profile reduction of the package. Write the proposed plan without waiting
  for confirmation. Set `delivery_mode: feature` unless the package requires
  each leaf to reach `main` separately (then `leaf`, with the reason).

## Language

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Keep issue titles concise and make completion criteria atomic and testable. Label the result STE-assisted, not certified ASD-STE100 compliance.

## Completion

The skill is complete when the human has a traceable, dependency-aware issue plan in which every leaf passes the size gate, Issue Reviewer returned `pass`, the human approved the plan, and GitHub publication returned `published` or `already-published`. A leaf becomes eligible for implementation only when its authoritative GitHub issue has the exact `rdy-to-implement` label.

After a leaf issue and its source product package receive explicit human approval, hand the user `/implementation-orchestrator` with the approved leaf issue, PRD, specification, and ADR or architecture-assessment paths.
