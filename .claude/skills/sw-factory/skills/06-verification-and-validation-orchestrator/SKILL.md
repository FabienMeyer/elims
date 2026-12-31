---
name: verification-and-validation-orchestrator
description: Coordinate independent technical verification and agent system validation for one implementation-complete ELIMS leaf issue, including correction routing and draft pull-request preparation.
argument-hint: "<leaf> <PRD> <specification> <architecture result> <Chapter 5 report> [traceability matrix]"
disable-model-invocation: true
model: haiku
---

# Verification and Validation Orchestrator

Run Chapter 6 for one implementation-complete leaf issue. Verification asks
whether the feature was built correctly; system validation asks whether the
completed system exhibits the approved observable behavior.

## Entry gate

Require the approved source artifacts, Chapter 5
`implementation-complete`, the latest `/code-reviewer` `pass` for the exact
diff, the review anchor of that pass (see
`${CLAUDE_SKILL_DIR}/../shared/rules/review-anchor.md`), and a complete bidirectional
traceability matrix. Pass the anchor to `/technical-verifier` and
`/system-validator`. Stop with
`verification-and-validation-blocked` when evidence, independence, or the
required environment is unavailable.
Run `${CLAUDE_SKILL_DIR}/../shared/scripts/validate_workflow.py` against the
approved artifacts and traceability matrix before invoking either verifier.
Treat findings as gate failures; validation does not substitute for review.
Require the policy version and approved workflow profile. Use
`../shared/templates/verification-evidence-receipt-template.json` to write the
receipt requested by the caller, then run
`${CLAUDE_SKILL_DIR}/../shared/scripts/assess_verification.py` with the approved
profile and exact review-anchor tree. Missing or malformed receipts fail closed.
The receipt holds only the items that `assess_verification.py` returns as
`required_evidence`. Do not record `documentation_review` or
`human_acceptance`: Chapters 7 and 8 own their gates.

## GitHub operations

Use the bundled `scripts/github_project.py` and `scripts/github_pr.py` for
read-only inspection and planned mutations. Run without `--apply` first.
Opening a draft pull request or changing Project status requires explicit
authorization and `--apply`. Never pass credentials to scripts. In an AFK
delivery run (`shared/scripts/afk_delivery.py`), the runner commits, pushes,
opens the draft pull request, and moves Project status after your verdict;
plan these steps and record the plan, but do not apply them.

## Read-only review gate

For each independent verification or validation pass, follow the isolated checkout procedure in
`${CLAUDE_SKILL_DIR}/../shared/rules/review-anchor.md`. Before accepting
the verdict, run this command from the reviewer's checkout using the
trusted runner copy of the script and the commit saved before delegation.

```bash
python -I "$TRUSTED_SCRIPTS/review_anchor.py" --base "$REVIEW_BASE" --review-start "$REVIEW_START"
```

Block on a missing checkout, failed check, or anchor mismatch. Discard
the verdict and repeat the review in a fresh checkout after correction.

## Workflow

1. Move the issue to `Technical verification` when authorized.
2. Invoke `/technical-verifier` in a fresh context. Give it the approved
   paths, the anchor, and the review packet of
   `${CLAUDE_SKILL_DIR}/../shared/scripts/review_context.py` (built as in
   Chapter 5, with `--head <candidate commit>`), not the Chapter 5 narrative.
   Wait for technical verification to finish. Require electronics review if
   the evidence contract requires `hardware_validation`, the approved factors
   include `electronics` or `hardware`, or the diff contains KiCad, SPICE, BOM,
   fabrication or assembly artifacts. Combine these triggers into one decision.
   If required, this orchestrator alone must invoke `/electronics-verifier`
   exactly once per Chapter 6 attempt in a fresh context for the same anchor.
   Otherwise skip it. Wait for completion before starting another verifier.
   Record its verdict under `hardware_validation` in the evidence receipt.
   Require `pass` to proceed. Route `findings` to Chapter 5 and treat `blocked`
   as a blocked technical verdict. Neither permits Chapter 6 to pass.
   When the evidence contract requires `security_review`, also invoke
   `/security-verifier` in a separate fresh context for the same anchor. A
   security `findings`, `blocked`, or `active-authorization-required` verdict
   prevents Chapter 6 from passing. Active authorization is never inferred
   from the AFK run.
3. On `fail`, route the exact finding to Chapter 5 and repeat every invalidated
   Chapter 5 check before starting a new verifier context. Move the issue back
   to `Implementation` when authorized.
4. After verifier `pass`, move to `Agent system validation` when authorized.
5. Invoke `/system-validator` in a fresh context.
6. On `fail`, route reproducible defects to the responsible phase. Any code
   correction requires new refactor consideration, code review, technical
   verification, and system validation.
7. Record criterion-level verification and validation evidence in the matrix.
   Record exact commands, durable artifacts, the common anchor, verifier
   identities, applicable change factors, limitations, and every justified
   `not-applicable` result in the evidence receipt.
8. Accept `high/pass`. Treat `low/block` as
   `verification-and-validation-blocked`. When the assessment is
   `medium/escalate`, both passes succeeded, and nothing else stops the
   chapter, return `verification-and-validation-escalated` and report each
   escalation reason. The runner saves the work and a human decides; never
   convert an escalation to a pass, drop a limitation to avoid it, or write an
   `ISSUE-<number>-limitations.json` file.
9. After Chapter 6 passes, commit and push the work branch only with explicit
   authorization. Confirm that the pushed head commit has the same review
   anchor as both passes (`review_anchor.py --head <commit>`). Then plan or open
   one draft pull request when authorized and move the issue to
   `Technical documentation`.

Never treat technical verification as a substitute for system validation or
system validation as human acceptance. A justified `not-applicable` system
validation verdict must explain every affected criterion.

Apply `${CLAUDE_SKILL_DIR}/../shared/rules/review-convergence.md`, including its
circuit breaker, to every correction route.

## Completion report

Return `verified-and-agent-validated` only when `/technical-verifier` returns
`pass` and `/system-validator` returns `pass` or justified `not-applicable` for
the same final diff and review anchor, and every required security and
electronics verification returns `pass`, and the assessment is `high/pass`.
Return `verification-and-validation-escalated` when the same conditions hold
but the assessment is `medium/escalate`. Return
`verification-and-validation-blocked` in every other case. Report the anchor, commands, scenario
evidence, defects and resolutions, traceability, draft pull-request state,
Project state, skipped checks, limitations, residual risks, receipt path,
confidence, and assessment action.

The next eligible command is [human-only] `/technical-documentation-orchestrator`.

Do not mark a pull request ready, merge, deploy, close issues, or claim
documentation completeness or human acceptance.
