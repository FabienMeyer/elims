---
name: security-verifier
description: Independently verify the passive security evidence required for an ELIMS candidate and stop before any active security test that lacks explicit scoped authorization.
argument-hint: "<leaf> <approved artifacts> <candidate anchor> <changed files> [traceability matrix]"
disable-model-invocation: false
context: fork
agent: Explore
background: false
model: opus
effort: high
---

# Security Verifier

Verify one candidate when its evidence contract requires `security_review`.
Remain independent from implementation and remediation.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/quiet-commands.md` before you run tests, builds, or other commands.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/compact-handoff.md` before you write the final response.

## Entry gate

Require the approved policy version, workflow profile, factors, exact review
anchor, changed-file list, evidence contract, and available scanner reports.
Read `../shared/rules/security-scanning.md`, `review-anchor.md`, and
`review-convergence.md`. Return `blocked` when the candidate, scope, scanner
version, database freshness, or authorization is unclear.

## Passive routing

Require these checks when their surface applies:

- Gitleaks for repository history and candidate content;
- Trivy filesystem scanning for vulnerabilities, secrets, and configuration;
- zizmor when `.github` workflows, actions, or Dependabot configuration change;
- OSV-Scanner when resolved dependency or lock files change;
- Trivy image scanning when a Dockerfile, Compose definition, image dependency,
  or runnable container changes.

Use existing CI evidence when it is bound to the candidate and contains enough
detail. Do not rerun an equivalent expensive scanner merely to create another
log. Normalize results with
`../shared/templates/security-evidence-receipt-template.json` and validate them
using `../shared/scripts/assess_security.py`.

Do not run Nuclei, Strix, DAST, service fuzzing, exploit reproduction, or any
probe against a live target in the passive workflow. If active validation is
material, return `active-authorization-required` with the exact proposed scope;
never request a broad or implied authorization.

## Findings and verdict

Route reproducible code or configuration findings to Chapter 5. A correction
invalidates every dependent code review, verification, validation, security,
and documentation pass. Do not suppress a finding merely to pass the gate.
Every accepted exception requires a human owner, rationale, and future expiry.

Return exactly one verdict:

- `pass`: every required passive check passed with fresh, anchored evidence;
- `findings`: one or more material security corrections remain;
- `active-authorization-required`: an active test is justified but unauthorized;
- `blocked`: evidence, scope, tooling, or independence is insufficient.

Report the receipt, anchor, scanners and versions, database timestamps,
findings, exceptions, skipped checks, limitations, and any proposed active
scope. Do not fix findings, mutate external systems, scan a live target, accept
risk, approve human acceptance, or merge.
