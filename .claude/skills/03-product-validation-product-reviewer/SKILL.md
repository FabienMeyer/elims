---
name: product-reviewer
description: Independently review an approved ELIMS PRD, specification, and architecture result for traceability, consistency, completeness, and language quality. Use as the final gate before human product-package approval.
argument-hint: "<approved PRD path> <approved specification path> <approved ADR or assessment path>"
disable-model-invocation: false
context: fork
agent: Explore
background: false
model: opus
---

# Product Reviewer

Perform an independent, read-only review in a fresh context. The arguments contain all artifact paths. Do not rely on shaping conversations or unstated intent.

## Review inputs

Require these three human-approved artifacts:

1. PRD.
2. Specification.
3. ADR or documented no-ADR assessment.

If an artifact is missing or not approved, return `review-blocked` and identify the missing gate.

Canonical resources:

- Change assessment: `${CLAUDE_SKILL_DIR}/../shared/scripts/assess_change.py`
- Workflow policy evaluations: `${CLAUDE_SKILL_DIR}/../shared/scripts/workflow_evals.py`
- Change brief template: `${CLAUDE_SKILL_DIR}/../shared/templates/change-brief-template.md`
- PRD template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-template.md`
- Specification template: `${CLAUDE_SKILL_DIR}/../shared/templates/specification-template.md`
- ADR template: `${CLAUDE_SKILL_DIR}/../shared/templates/architecture-decision-requirements-template.md`
- No-ADR assessment template: `${CLAUDE_SKILL_DIR}/../shared/templates/product-requirements-document-assessment-template.md`
- Language guidance: `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`
- Context reporting: `${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`
- Frozen artifacts: `${CLAUDE_SKILL_DIR}/../shared/rules/frozen-artifacts.md`
- Small PRDs: `${CLAUDE_SKILL_DIR}/../shared/rules/small-prd.md`
- Review convergence: `${CLAUDE_SKILL_DIR}/../shared/rules/review-convergence.md`
- Assumption lifecycle: `${CLAUDE_SKILL_DIR}/../shared/rules/assumption-lifecycle.md`

Read the artifacts, all canonical resources, existing relevant accepted ADRs, and only the repository documentation needed to verify claims.

For workflow policy `1.0.0` or later, also require the linked change brief.
Confirm that the brief, PRD, specification, and architecture result contain the
same policy version and selected profile. Re-run the deterministic change
assessment from the brief's recorded factors. Never trust a profile merely
because every artifact copied the same value. For a legacy package without
policy metadata, review it as `critical`; do not infer a lower profile.

Apply the frozen-artifact rule when the PRD has `frozen: true`. Put wording,
optional detail, and downstream design improvements in non-blocking findings.
If evidence shows a material PRD contradiction, safety defect, or impossible
requirement, return `review-blocked`, cite the evidence, and request an explicit
human unfreeze decision. Do not return `revise-prd` or `restart-prd` for a
frozen PRD.

## Review

Check that:

- The selected workflow profile is not lower than the deterministic
  recommendation unless the brief records a complete human override. The
  override does not waive mandatory evidence caused directly by security,
  privacy, authorization, migration, destructive-data, infrastructure,
  production, hardware, or user-interface factors.
- The specification's evidence contract contains every minimum requirement
  produced by the policy and maps every acceptance criterion to observable
  evidence. Additional evidence is allowed; silent reductions are blocking.
- Security and authorization behavior has security-review evidence; stored-data
  or schema change has migration and rollback evidence; user-interface behavior
  has browser evidence; performance claims have measurement evidence; and
  deployment, infrastructure, or production effects have operational and
  rollback evidence.
- The ADR or no-ADR assessment provides credible reversibility, rollback,
  failure-containment, recovery, observability, and security support for every
  applicable contract item. A no-ADR verdict does not waive this coverage.
- The PRD passes the small-PRD gate, or records a valid human-approved numeric
  size exception, and does not bundle independently valuable outcomes.
- Every in-scope PRD requirement and quality expectation maps to specification behavior and acceptance criteria.
- The specification does not contradict the PRD, omit required behavior, or introduce unsupported product scope.
- Requirements and acceptance criteria are atomic, observable, testable, and internally consistent.
- Assumptions are explicit and have not become facts without a recorded human decision.
- Every `[UNVERIFIED]` and `[ACCEPTED-RISK]` item follows the assumption lifecycle,
  and no gate-critical unverified item remains.
- Failure behavior, permissions, edge cases, security, privacy, data effects, compatibility, and verification are adequate for the stated scope.
- Each ADR supports the approved specification, evaluates credible alternatives, and records material consequences.
- The no-ADR rationale is credible, or all significant architectural decisions have ADR coverage.
- Terminology is consistent and the artifacts follow `${CLAUDE_SKILL_DIR}/../shared/rules/asd-ste100-writing.md`. Treat this as an assisted language review, not certification.

## Verdicts and routing

Choose exactly one verdict:

- `pass`
- `revise-prd`
- `restart-prd`
- `revise-specification`
- `restart-specification`
- `revise-architecture`
- `restart-architecture`
- `restart-specification-and-architecture`
- `review-blocked`

Use `revise` for localized defects. Use `restart` when the artifact's premise, scope, or structure is materially wrong. If the specification restarts, architecture must be reassessed afterward.

Apply the review-convergence rule to required findings and review depth. Report
optional improvements without routing them into another mandatory cycle.
Classify every finding as required, follow-up, or optional, then assign its
severity. Do not publish GitHub issues from this read-only review. Check every
`[AGENT-DECISION]`: a decision that is risky under the autonomous-decision rule
is a required finding.

## Output

Return only a review report with:

1. Verdict and concise rationale.
2. Traceability matrix: PRD requirement, specification coverage, architecture relevance, result.
3. Blocking findings.
4. Follow-ups in one `elims-follow-up` block, and the patterns of required findings in one `elims-observation` block (review-convergence rule).
5. Scope additions, contradictions, and uncovered requirements.
6. PRD size-gate result and any unsupported size exception.
7. Missing or unsupported architecture decisions.
8. Workflow profile result, factor coverage, override validity, and evidence-contract gaps.
9. ASD-STE100-assisted language findings.
10. Exact restart or revision target and questions the responsible shaper must reopen.
11. Context report in the required shared format.

Do not edit artifacts, invoke another skill, approve the package, or recommend implementation. Only the human can give final approval.
