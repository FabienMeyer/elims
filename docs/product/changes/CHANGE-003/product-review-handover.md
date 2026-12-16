# Independent product review of the reapproved factory definition

**Verdict `pass`.** The Product Reviewer reviewed PRD-003, SPEC-003, ADR-003
and the CHANGE-003 brief in a fresh, read-only Codex session on 2026-12-16.
The reviewed tree is `62a45e48d317723b991545b9b9dc1c2bcadce44b`.
The owner approved the three definition documents at `a03ac5c`. The owner
subsequently placed two additional acceptance criteria on the Wave A leaf.
[Recorded reapproval](https://github.com/FabienMeyer/elims/commit/a03ac5c55e60cc9104ac9d63a38c3d6a1e1f1561)
and [owner decision on issue #139](https://github.com/FabienMeyer/elims/issues/139#issuecomment-7780686030).

The planning runner recorded a product-review pass from the owner's decision.
This independent review took place after that record. The separate issue
review passed in round two. The plan assigns both owner criteria to ISSUE-302
and gives ISSUE-304 and ISSUE-305 responsibility for removing the three
temporary workflow exceptions.
[Planning revision](https://github.com/FabienMeyer/elims/commit/647a78f44a067fa8521036655c49609e45227122).

## Findings and decisions

The revised definitions address F1 through F9 in the prior product review.
AC-1 through AC-5 and AC-30 cover separate jobs, separate identities and
content-bound human gates. AC-31 covers the approved protected-path exception.
AC-18 and AC-33 distinguish resume from retry. AC-27 through AC-29, AC-32
and AC-35 cover timing, rollback, redaction and blocking. The specification
records the owner's choice of manifest ref and the remaining runtime and
repository checks. [Prior review](https://github.com/FabienMeyer/elims/blob/da8826734c97b8fb9916d4e6d8600f625d9f3001/docs/product/changes/CHANGE-003/product-review.md).

| Finding | Evidence required for Wave A |
| --- | --- |
| R1 / OC-1 | Every job holding the automation credential checks out the base SHA or `main` and executes only trusted files. Workflow lint covers status, merge, label waves, learn, report, main guard, feature, planning and the trusted delivery job. |
| R2 / OC-2 | Credential-holding jobs disable caching. The session job saves no cache. Workflow lint fails a credential-holding job with a cache step. |

The owner's decision resolves the definition findings. On the reviewed
baseline, the status job still runs a script from the pull request checkout
with the automation credential. The three temporary plan exceptions must
all be removed and the lint cases must pass to establish Wave A coverage.
[Status workflow at the reviewed commit](https://github.com/FabienMeyer/elims/blob/62a45e48d317723b991545b9b9dc1c2bcadce44b/.github/workflows/elims-status.yml#L44-L52).

## Requirements and verification

| Requirements | Specification coverage | Architecture and evidence |
| --- | --- | --- |
| PR-1 through PR-3 | AC-1 through AC-5, AC-30, OC-1, OC-2 | Job boundary, trusted base, distinct automation identity and authenticated human gate |
| PR-4 through PR-6 | AC-6 through AC-11, AC-31, AC-32 | Protected paths, derived risk, authorized notes and redaction of persisted and published output |
| PR-7 through PR-9 | AC-12 through AC-18, AC-21, AC-22, AC-33 | Run identity, structured stops, sequential verification and durable recovery |
| PR-10 through PR-13 | AC-19, AC-20, AC-23 through AC-26, AC-34 | Definition checks, measured agent runs and deterministic regressions |
| QE-1 through QE-4 | Regression suite, AC-3, AC-28, AC-29, AC-35 and OC-1/OC-2 | Independent validation, blocked violations and rollback evidence |
| QE-5 through QE-8 | Sequential delivery, AC-22, AC-25, command compatibility and AC-27 | Ordered verification, deterministic checks, alias compatibility and measured overhead |

The owner granted the size exception for 13 product requirements and eight
quality expectations. Policy 1.8.0 selects the critical profile for the five
factors in the brief. The evidence contract covers focused and regression
tests, system, security, rollback and operational validation, documentation
review and human acceptance. AC-27 adds performance measurement.

The reviewer ran `assess_change.py` with authorization, cross-component,
deployment, infrastructure and security. It returned `critical` with no
override. All five `workflow_evals.py` cases passed. There are no new
blocking findings, follow-ups or upstream revisions. The earlier follow-ups
remain recorded in the prior review. Language review was STE-assisted.
