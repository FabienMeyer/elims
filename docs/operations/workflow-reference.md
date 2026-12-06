# ELIMS workflow reference

The ELIMS workflow moves one approved change through eight chapters. The
canonical executable policy is `.claude/skills/shared/workflow_policy.py`.
Skills interpret specialist evidence; they do not redefine risk exceptions,
status transitions, or minimum evidence.

| Chapter | Outcome | Automated evidence | Human gate |
| --- | --- | --- | --- |
| 1. Discovery | Assessed change and focused PRD | Profile and evidence contract | PRD approval |
| 2. Definition | Specification and architecture result | Acceptance-to-evidence mapping | Definition approval |
| 3. Product validation | Independently reviewed package | Policy and planted-case checks | Required findings resolved |
| 4. Delivery planning | Approved, published leaf graph | Dependencies, ownership, retry budget | Issue-plan approval |
| 5. Implementation | Reviewed implementation | TDD, traceability, review anchor | Independent code review |
| 6. Verification | Verified and agent-validated candidate | Evidence receipt and confidence assessment | Medium confidence or blockers |
| 7. Documentation | Reviewed reader-facing documentation | Impact, freshness, and drift assessment | Required documentation findings |
| 8. Acceptance | Accepted or explicitly waived candidate | Exact-commit acceptance and merge readiness | Human execution unless policy permits waiver |

Hardware changes add two specialist passes to the same chapter gates:
`/electronics-design-engineer` implements the approved KiCad/SPICE and
manufacturing artifacts in Chapter 5, and `/electronics-verifier`
independently checks datasheets, ERC/DRC, simulations, BOM, and fabrication
outputs in Chapter 6. Hardware evidence cannot waive physical human acceptance.

## Automation boundary

The AFK runner can execute Chapters 5–7 and prepare Chapter 8. It can continue
past a gate only when the policy, receipts, anchors, and run manifest agree.
It cannot approve requirements, lower a profile, resolve its own blocker,
simulate human acceptance, authorize production access, or waive sensitive
evidence.

A low-risk label is only one waiver input. Human acceptance remains required
when the approved profile or factors require it, including significant,
critical, UI, hardware, security, privacy, authorization, migration,
production, or infrastructure changes.

## Durable evidence

The [documentation structure](../structure.md) defines ownership, lifecycle
directories, and the difference between planning artifacts and reader-facing
component documentation.

| Evidence | Location |
| --- | --- |
| Change brief and profile | `docs/product/changes/` |
| Product requirement | `docs/product/requirements/<state>/` |
| Cross-component specification | `docs/specifications/<state>/` |
| System architecture decision | `docs/decisions/<state>/` |
| Reviewed issue plan | `docs/product/issues/<state>/` |
| Product workflow state | `docs/product/workflows/<PRD-ID>/workflow.md` |
| Traceability matrix | `docs/product/traceability/` |
| Chapter 6 receipt and assessment | `docs/product/traceability/ISSUE-<number>-ch06*.json` |
| Required security receipt | `docs/product/traceability/ISSUE-<number>-security.json` |
| Chapter 7 receipt and assessment | `docs/product/traceability/ISSUE-<number>-ch07*.json` |
| Human acceptance | `docs/product/traceability/ISSUE-<number>-acceptance.json` |
| Append-only recovery state | `artifacts/afk-delivery/<number>/` |

Receipts are bound to the current policy, approved profile and factors, and
the relevant review anchor or candidate commit. Changing the candidate after a
pass invalidates the dependent evidence.

## Deterministic checks

```powershell
uv run python .claude/skills/shared/scripts/workflow_evals.py
uv run python .claude/skills/shared/scripts/delivery_evals.py
uv run python .claude/skills/shared/scripts/validate_workflow.py
uv run pytest -q .claude/skills/shared/tests
```

The product evaluations plant classification and evidence omissions. The
delivery evaluations plant stale anchors, non-documentation mutations,
unsafe acceptance waivers, and acceptance for an old commit.

## Security verification modes

The Chapter 6 security verifier routes passive checks from the changed
surfaces: Gitleaks and Trivy filesystem scanning form the baseline; zizmor is
required for GitHub workflow changes; OSV-Scanner is required for dependency
lock changes; and Trivy image scanning is required for container changes.
Scanner evidence records versions, reports, and advisory database timestamps.
Exceptions need a human owner, rationale, and expiry.

Nuclei, Strix, DAST, service fuzzing, exploit reproduction, and probes against
a running target are active security tests. They are excluded from the normal
AFK authorization. They require a separate human-approved scope naming the
target, environment, techniques, rate and budget limits, expiry, retention,
and emergency stop. Production is never an implied target.

## Merge conditions

A candidate can merge only when the pull request head is unchanged, required
CI succeeds on that head, Chapter 6 is `high/pass`, Chapter 7 passes, no blocker
remains, Project status is `Ready to merge`, and required human acceptance is
recorded for the same issue and commit. The merge workflow uses a matching-head
merge to prevent a later push from inheriting an earlier authorization.
