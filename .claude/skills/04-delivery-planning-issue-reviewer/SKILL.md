---
name: issue-reviewer
description: Independently review an ELIMS issue hierarchy before approval, checking every leaf and child against its issue definition and the main issue against the approved specification and architecture result.
argument-hint: "<proposed issue plan path> <approved specification path> <approved ADR or assessment path>"
disable-model-invocation: false
context: fork
agent: Explore
background: false
model: opus
---

# Issue Reviewer

Perform an independent, read-only review in a fresh context. Review every issue in the proposed hierarchy and return evidence-based verdicts. Do not rely on the issue-shaping conversation or unstated intent.

## Entry gate

Use `$ARGUMENTS` to locate the proposed issue plan, approved specification, and approved ADR or no-ADR assessment. Follow their links to the approved PRD and latest passing product-review report.

Require:

1. A complete proposed issue plan with one main issue and all child and leaf issue definitions.
2. Human-approved PRD, specification, and ADR or assessment.
3. A passing Product Reviewer result for that exact product package.
4. No unresolved planning question that changes scope, hierarchy, dependencies, or verification.

If an input or gate is missing, return `review-blocked` and identify it. Do not infer approval from document completeness.

Canonical resources:

- Issue-plan template: `${CLAUDE_SKILL_DIR}/../shared/templates/issue-plan-template.md`
- Workflow policy: `${CLAUDE_SKILL_DIR}/../shared/rules/workflow-policy.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Review convergence: `${CLAUDE_SKILL_DIR}/../shared/rules/review-convergence.md`
- Assumption lifecycle: `${CLAUDE_SKILL_DIR}/../shared/rules/assumption-lifecycle.md`
- Issue, label, and branch conventions: `docs/contributing/issues-and-branches.md`

Read these resources, all supplied artifacts, and only the repository documentation needed to verify issue claims.

Apply the review-convergence rule. Use adaptive depth based on each issue's
risk, and make only material findings required. Verify that assumption and risk
items have an owner, resolution or reassessment step, and an appropriate leaf.
Classify every finding as required, follow-up, or optional before assigning
severity. Follow-up and optional findings do not change an issue verdict; this
read-only review does not authorize or publish a separate GitHub issue.

## Review every non-main issue

Review every direct child, nested child, child tracking issue, and leaf issue against its own issue definition. Do not approve an issue only because the overall hierarchy appears complete.

For each issue, check that:

- its outcome, included scope, excluded scope, dependencies, constraints, completion criteria, and verification evidence agree with one another;
- its title and body describe the same outcome;
- its title, type, area, risk, impact, and workflow labels follow the canonical conventions;
- its change factors are exactly the package factors that its own scope
  touches plus any stricter factor it introduces, its workflow profile matches
  `recommend_profile` for those factors, and its risk is consistent with its
  factors and evidence contract; a leaf that inherits a factor its scope does
  not touch is a required finding, because it adds unnecessary evidence and
  human gates;
- every referenced requirement, acceptance criterion, and ADR constraint exists and is represented accurately;
- completion criteria are atomic, observable, and sufficient to prove the defined outcome;
- verification evidence covers success, relevant failure behavior, and applicable security, privacy, migration, rollout, documentation, and compatibility effects;
- dependencies are necessary, correctly directed, and do not create a cycle;
- exclusive resources and external boundaries are explicit; leaves in the same
  dependency-ready wave do not overlap, and `unknown` ownership is serialized;
- it does not duplicate, contradict, or silently absorb a sibling's scope;
- its parent relationship is correct and its work contributes to the parent's defined outcome.
- `rdy-to-implement` is absent from tracking issues, blocked leaves, and unresolved work. Treat it in the proposed plan as a planned publication label, not evidence that implementation is already authorized.
- every implementation leaf intended for publication declares `rdy-to-implement`, and no plan text claims that the label is authoritative before review, plan approval (human or the policy approval of the planning runner), and GitHub publication complete.
- every leaf carries its applicable evidence contract, retry budget, human
  gate, and expected evidence-receipt path;

For each leaf, also check that it contains implementation work, passes every size-gate rule, can be delivered and verified independently, and is suitable for one focused change.

For each child tracking issue, also check that it contains no implementation work, that its children collectively satisfy its outcome, and that it closes only when all children pass. Report missing, surplus, or overlapping child coverage.

Assign each non-main issue exactly one verdict:

- `pass`
- `revise`
- `split-required`
- `merge-required`
- `remove`
- `review-blocked`

## Review the main issue

Review the main tracking issue directly against the approved specification and ADR or no-ADR assessment. Use the PRD only to detect unsupported scope or contradictions.

Check that:

- the main outcome covers all and only the approved specification scope intended for this delivery;
- every in-scope specification acceptance criterion maps to one primary leaf issue;
- the hierarchy collectively implements all applicable ADR constraints and does not introduce a conflicting architecture decision;
- specification behavior, failure paths, permissions, data effects, migration, compatibility, security, privacy, operations, and documentation have issue coverage where required;
- the main issue contains tracking and completion semantics but no implementation work;
- the hierarchy is dependency-complete, acyclic, and ordered consistently with the ADR and migration needs;
- no child or leaf introduces behavior absent from the specification or architecture result.

Assign the main issue exactly one verdict:

- `pass`
- `revise-main`
- `revise-children`
- `revise-main-and-children`
- `return-to-specification`
- `return-to-architecture`
- `review-blocked`

Return to a shaper only for a genuine source-artifact defect or missing decision. Planning defects return to Issue Shaper.

## Overall verdict

Return exactly one overall verdict:

- `pass` when the main issue and every non-main issue pass;
- `revise-issue-plan` when Issue Shaper can correct all findings without changing approved product or architecture decisions;
- `return-to-specification` when the approved behavior is contradictory or insufficient for decomposition;
- `return-to-architecture` when an architectural decision is missing, contradictory, or insufficient for decomposition;
- `review-blocked` when evidence or an approval gate is unavailable.

One passing issue cannot offset another issue's failure. Any non-pass issue verdict prevents an overall `pass`.

## Output

Return only a review report with:

1. Overall verdict and concise rationale.
2. Main-issue verdict and findings against the specification and ADR or assessment.
3. One row for every non-main issue: identifier, type, parent, verdict, issue-definition result, and finding references.
4. Acceptance-criteria coverage matrix showing the primary leaf and any supporting issues.
5. ADR-constraint coverage matrix.
6. Dependency-cycle and ordering result.
7. Parallel-ownership conflict result and proposed safe waves.
8. Workflow-profile, risk, and evidence-contract result for every leaf.
9. Blocking findings with artifact, section, and evidence.
10. Follow-ups in one `elims-follow-up` block, and the patterns of required findings in one `elims-observation` block (review-convergence rule), and ASD-STE100-assisted language findings.
11. Exact revision target and the questions the responsible shaper must reopen.
12. Context report in the required shared format.

Do not edit the issue plan, source artifacts, code, or external tracker. Do not invoke another skill or approve the hierarchy. Only a human can approve the reviewed issue plan.
