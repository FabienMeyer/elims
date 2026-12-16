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

---

## Re-review (2026-12-16, after the revisions of 7f059b0 and the re-approval a03ac5c)

- **Reviewed artifacts:** `PRD-003`, `SPEC-003`, `ADR-003` at commit `62a45e4`.
- **Reviewer:** `/product-reviewer`, in a forked fresh context. Recorded by the planning runner as a faithful summary. The reviewer made no edit and did not approve the package.
- **Policy check:** policy 1.8.0 and profile `critical` agree. `workflow_evals.py` passes 5 of 5. The evidence contract is complete.

### Re-review verdict

**`revise-specification`**, then a local revision of ADR-003 (decision 3, Security and operations, Verification). Product review is **not** `pass`. The package is human-approved, so the two new required findings are `planning-needs-decision` questions for the owner.

### Status of F1 to F9

All resolved: F1 (job split, AC-1 checks `/proc`), F2 (App or bot identity, AC-30), F3 (only the declared `infrastructure` factor lifts the block, AC-31), F4 (resume reuses the attempt, AC-33), F5 (AC-27 and AC-35), F6 (AC-28 and AC-29), F7 (redaction of manifest, ref, receipts, uploads, AC-32), F8 (assumption rows), F9 (D-1 is a `[HUMAN-DECISION]`).

### Findings on trusted workflows and caches

| ID | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| R1 | high | PR-2 is checked for `elims-merge` only (AC-3). `elims-status` runs on `pull_request`, checks out the merge commit, and runs `status.py` from it with `ELIMS_AUTOMATION_TOKEN`. A leaf that changes `status.py` (every PRD-003 leaf may) runs candidate code with the automation credential. Other credential-holding workflows are not covered by a criterion. | `.github/workflows/elims-status.yml` l.13-14, 44, 50-52; SPEC-003 PR-2 row and AC-3; ADR-003 decision 3 and Verification |
| R2 | high | The trust boundary does not cover the Actions cache. `elims-delivery.yml` sets `enable-cache: true` in the session job; `elims-learn`, `elims-report`, and `elims-main-guard` restore the uv cache while they hold the automation token. A session can poison a cache that a credential-holding job loads. | `elims-delivery.yml` l.78-79; `elims-learn.yml` l.38; `elims-report.yml` l.40; `elims-main-guard.yml` l.114 |

Recommended corrections: (R1) a criterion that every job that references the automation credential checks out the base SHA or `main` and runs no candidate file, with a workflow-lint case over all such workflows; (R2) an ADR constraint that credential-holding jobs restore no cache that an untrusted job can write and the session job saves none, with a lint case.

### New follow-ups

```elims-follow-up
{"title": "Add GitHub App and OAuth token prefixes to redaction patterns", "type": "security", "components": ["sw-factory"], "finding": "SPEC-003 lists only ghp_, github_pat_ and sk-ant-; the App installation token and GITHUB_TOKEN use ghs_, and gho_/ghu_/ghr_ are not covered.", "why_not_blocking": "Known secret values are also redacted, and the trusted job knows the App token value.", "suggestion": "Add ghs_, gho_, ghu_, ghr_ and PEM private-key patterns, with one AC-32 case each.", "reviewer": "product-reviewer"}
{"title": "Fail closed when the automation login is a gate owner", "type": "security", "components": ["sw-factory"], "finding": "ADR-003 runs the owner's PAT beside the App until validated, while SPEC-003 says the automation never acts under the owner's login; no order between PAT retirement and ELIMS_AUTHENTICATED_GATES=1 is stated.", "why_not_blocking": "The trusted job applies labels from a base-code transition table, so no gate label is applied today.", "suggestion": "Refuse ELIMS_AUTHENTICATED_GATES=1 while the automation login is in ELIMS_GATE_OWNERS, and retire the PAT before the flag is turned on.", "reviewer": "product-reviewer"}
{"title": "Correct ADR-003 decision 3 and record the session OAuth token risk", "type": "security", "components": ["sw-factory", "github-actions"], "finding": "ADR-003 decision 3 says jobs that hold a secret never run candidate code, but the session job holds CLAUDE_CODE_OAUTH_TOKEN and runs candidate code.", "why_not_blocking": "PR-1 concerns GitHub write credentials, and the OAuth exposure exists today.", "suggestion": "Say 'the automation credential' in decision 3, and record the readable OAuth token as an [ACCEPTED-RISK] with its mitigation.", "reviewer": "product-reviewer"}
{"title": "State that PAT retirement is not reverted by a package revert", "type": "documentation", "components": ["docs"], "finding": "ADR-003 says each package reverts in one merge, but a revert after the PAT secret is removed restores workflows that reference a missing secret.", "why_not_blocking": "Reverting to the exposed-PAT state is not a wanted recovery.", "suggestion": "Name roll-forward or token re-issue as the recovery for the identity package.", "reviewer": "product-reviewer"}
{"title": "Define the reference diff and timing boundary for AC-27", "type": "performance", "components": ["sw-factory"], "finding": "AC-27 uses 'a typical diff' and does not say whether trusted-job start-up and artifact download count toward 2 minutes.", "why_not_blocking": "QE-8 has a criterion and an evidence type.", "suggestion": "Fix a reference diff size and state the measured interval in the manifest.", "reviewer": "product-reviewer"}
{"title": "Tag open assumptions and add App access to a user-owned Project", "type": "documentation", "components": ["docs"], "finding": "SPEC-003 uses 'Open' without [UNVERIFIED]; whether a GitHub App reaches the user-owned Project is not in the assumption table; PRD-003 still names the automation PAT.", "why_not_blocking": "D-3 accepts either an App or a bot account.", "suggestion": "Add [UNVERIFIED] tags with gates, and add the Project-access row with gate 'before Wave A system validation'.", "reviewer": "product-reviewer"}
{"title": "Specify chapter chaining and integration ruleset for the two-job model", "type": "maintenance", "components": ["sw-factory", "github-actions"], "finding": "ADR-003 has two jobs per chapter but does not say how chapters and Chapter 5-6 correction loops chain across jobs; the integration/* ruleset has no SPEC behavior or AC.", "why_not_blocking": "PRD risk records the redesign risk, and planning can decide the mechanism.", "suggestion": "Record the chaining mechanism and trace the ruleset to an AC or a follow-up.", "reviewer": "product-reviewer"}
```

```elims-observation
{"pattern": "privileged-workflow-inventory-incomplete", "class": "required", "phase": "product-review", "components": ["sw-factory", "github-actions"], "lesson": "Verify a trusted-code rule against every workflow job that references the privileged secret, not one example; pull_request checkouts default to candidate code."}
{"pattern": "cross-job-cache-poisoning", "class": "required", "phase": "product-review", "components": ["sw-factory", "github-actions"], "lesson": "A job split is a boundary only when the privileged job restores no cache, artifact, or tool state that the untrusted job can write."}
```

---

## Resolution of R1 and R2 (2026-12-16, owner answer of 18:03Z)

- **Decision maker:** Fabien Meyer, in the planning issue.
- **Decision:** SPEC-003 and ADR-003 stay unchanged. R1 and R2 tighten the approved credential split (PR-2, ADR-003 decisions 1 and 3) and change no approved behavior, so no new approval round is needed. Both become acceptance criteria of the Wave A leaf of the issue plan.
- **R1 → OC-1:** every job that references the automation credential checks out the base SHA or `main` and runs no candidate file. A workflow-lint regression case enforces it over every listed workflow and the trusted delivery job.
- **R2 → OC-2:** credential-holding jobs set `enable-cache: false`, the session job saves no cache, and a lint case fails any credential-holding job that has a cache step.
- **Plan:** `docs/product/issues/approved/ISSUE-PLAN-003-software-factory-v2.md`, ISSUE-302 (with ISSUE-304 and ISSUE-305 for the new jobs).
- **Effect on the verdict:** R1 and R2 are resolved by recorded owner decision and plan criteria. The planning runner recorded `product_review: pass` on this basis. The decision of the owner, not a new product review, is the evidence.

The subsequent [independent product review](product-review-handover.md)
returned `pass` for the same definition and the two owner criteria.
