# Product review report: PRD-003 (software factory v2 harness hardening)

- **Reviewed artifacts:** `PRD-003`, `SPEC-003`, `ADR-003`, and the CHANGE-003 brief, at the revisions of `main` on 2026-12-16 (approval commit `9953ac8`).
- **Reviewer:** `/product-reviewer`, in a forked fresh context. Recorded by the planning runner as a faithful summary. The reviewer made no edit and did not approve the package.
- **Policy check:** policy 1.8.0 and profile `critical` agree in all four artifacts. `assess_change.py` with the five brief factors recommends `critical`. `workflow_evals.py` has no failure. The evidence contract has every policy minimum. The numeric size exception is valid.

## Verdict

**`revise-specification`**, followed by a restart of ADR-003. Product review is **not** `pass`.

The package is human-approved, so these required findings are `planning-needs-decision` questions for the owner. They are not a rework by the planning runner.

## Required findings

| ID | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| F1 | critical | The credential split inside one job is not a boundary. The session and the PAT share one GitHub-hosted job and one user. A session that runs shell commands can read `/proc/<pid>/environ` or runner memory. AC-1 checks only `env` and git configuration, so it passes while the PAT is readable. PR-1, PR-2 and QE-3 are not met. | `.github/workflows/elims-delivery.yml` lines 53-59 and 96-98; ADR-003 decision 1; SPEC-003 "Permissions and access control" |
| F2 | high | Gate authentication cannot tell the owner from the automation. The PAT is a maintainer's classic PAT, so automation actions carry the owner login that is in `ELIMS_GATE_OWNERS`. The owner cannot approve a PR that the PAT opened. A label is not bound to content. PR-3 is not met. | `docs/operations/afk-implementation.md` lines 494-498; SPEC-003 "Gates"; ADR-003 decision 4 |
| F3 | high | The protected-path exception defeats itself. A change to `.claude/**` derives the `infrastructure` factor, and that factor lifts the block. AC-6 cannot pass as written. | SPEC-003 "Post-session checks" and "Risk" |
| F4 | medium | Resume can repeat mutations. `start_chapter` adds one to the attempt at every start, so a resumed chapter gets new mutation keys. No criterion checks non-repetition. | `run_manifest.py` `start_chapter`; SPEC-003 "Checkpoints", AC-18 |
| F5 | medium | QE-8 (2 minutes) has no criterion and no performance evidence. QE-2 (100% block) has no criterion that checks blocking. | PRD-003 quality expectations; SPEC-003 AC-25 |
| F6 | medium | Rollback evidence tests only the flag-on state. No criterion covers flag off or the revert of the packages without a flag. | SPEC-003 evidence contract |
| F7 | medium | Redaction covers logs and comments only. The manifest ref, the receipts, and the uploaded artifacts are not covered (PR-6). | SPEC-003 "Security and privacy", AC-10 |
| F8 | medium | Two unknowns of the brief are not in the assumption table: branch protection on `main` and `integration/*`, and whether `disable-model-invocation` blocks a call at runtime. | CHANGE-003 brief; SPEC-003 "Assumption lifecycle" |
| F9 | medium | SPEC-003 `[AGENT-DECISION] D-1` (the manifest ref) is a new persistence location and is risky under the autonomous-decision rule. It needs a recorded human decision. | SPEC-003 "Decisions" |

## Follow-ups

```elims-follow-up
{"title": "Sync approval body text with approved frontmatter", "type": "documentation", "components": ["docs"], "finding": "PRD-003, SPEC-003 and ADR-003 say 'Pending' in the Approval section while the frontmatter is approved.", "why_not_blocking": "Frontmatter and the flow.py approval commit 9953ac8 record the gate.", "suggestion": "Replace the Approval body text with the recorded approval.", "reviewer": "product-reviewer"}
{"title": "Define the security-factor path list and add derived-factor cases", "type": "security", "components": ["sw-factory"], "finding": "SPEC-003 'Risk' says 'authentication and authorization modules' without paths; AC-8 covers only migration.", "why_not_blocking": "The union rule is stated; the path list can be fixed in planning.", "suggestion": "List the paths in workflow_policy.py and add one acceptance case per derived factor.", "reviewer": "product-reviewer"}
{"title": "Correct traceability of non-PRD-specific acceptance criteria", "type": "documentation", "components": ["docs"], "finding": "AC-22 is traced to PR-8 but is a Wave C skill fix; the /factory-status alias (QE-7) and the kicad-happy pin have no criterion.", "why_not_blocking": "The behaviors are in PRD scope.", "suggestion": "Re-trace AC-22 and add criteria for QE-7 and the pin.", "reviewer": "product-reviewer"}
{"title": "Cover note posting when gh fails and job-level cancellation", "type": "bug", "components": ["sw-factory"], "finding": "AC-16 expects a note after gh fails, but a GitHub job timeout or cancel is not covered.", "why_not_blocking": "Main outcome classification is specified; this is an edge path.", "suggestion": "Add an always() or cancelled() workflow step that posts the note and the Blocked status.", "reviewer": "product-reviewer"}
{"title": "Limit analyst write scope over approved plans and change briefs", "type": "security", "components": ["sw-factory"], "finding": "The Analyst scope docs/product/** includes approved issue plans and briefs that hold declared factors and ownership.", "why_not_blocking": "Derived factors and authenticated gates limit the effect.", "suggestion": "Exclude approved/ directories and brief factor fields from session write scopes.", "reviewer": "product-reviewer"}
```

```elims-observation
{"pattern": "same-host-credential-split", "class": "required", "phase": "product-review", "components": ["sw-factory", "github-actions"], "lesson": "A secret referenced in a job is readable by any code in that job on a sudo runner; isolate untrusted sessions in a job without the secret."}
{"pattern": "gate-identity-equals-automation-identity", "class": "required", "phase": "product-review", "components": ["sw-factory"], "lesson": "Authenticate human gates with an identity the automation never uses, and bind the action to a content hash or commit."}
{"pattern": "derived-factor-self-exemption", "class": "required", "phase": "product-review", "components": ["sw-factory"], "lesson": "A gate exception must use declared, approved factors, never factors derived from the change it guards."}
{"pattern": "resume-idempotency-undefined", "class": "required", "phase": "product-review", "components": ["sw-factory"], "lesson": "Define which mutations a resumed attempt may repeat, and test non-repetition, not only re-execution."}
{"pattern": "quality-expectation-without-ac", "class": "required", "phase": "product-review", "components": ["docs"], "lesson": "Trace every QE with a numeric threshold to an AC and an evidence type."}
{"pattern": "rollback-evidence-flag-on-only", "class": "required", "phase": "product-review", "components": ["docs"], "lesson": "Rollback evidence needs flag-off and revert ACs, not flag-on ACs."}
{"pattern": "redaction-scope-logs-only", "class": "required", "phase": "product-review", "components": ["sw-factory"], "lesson": "Apply secret redaction to every published artifact: manifests, refs, receipts, and comments."}
{"pattern": "brief-unknowns-dropped", "class": "required", "phase": "product-review", "components": ["docs"], "lesson": "Carry every brief unknown into the specification assumption lifecycle with an [UNVERIFIED] tag and gate."}
{"pattern": "risky-agent-decision-persistence", "class": "required", "phase": "product-review", "components": ["sw-factory"], "lesson": "A new persistence location or pushed ref is a risky decision and needs a recorded human choice."}
```

## Revision target

SPEC-003: "Permissions and access control", "Gates", "Post-session checks", "Checkpoints", "Security and privacy", "Assumption lifecycle", "Decisions", "Requirements addressed", the acceptance criteria, and the evidence mapping. Then restart ADR-003: decisions 1 and 4 change, and a decision for the manifest store is added.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.
