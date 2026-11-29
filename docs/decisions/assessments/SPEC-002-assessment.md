---
specification: SPEC-002
title: No-ADR assessment of six architecture questions of SPEC-002
status: approved
assessed_by: Claude Code (assistant), for human approval
assessed_at: 2026-11-28
approved_by: Fabien Meyer
approved_at: 2026-11-28
result: adr-not-required
---

## Assessment

SPEC-002 lists 14 architecture questions (AQ1 to AQ14). ADR-005 decides AQ1, AQ2, AQ3, AQ5, and AQ13. ADR-006 decides AQ9, AQ10, and AQ14. This assessment covers the six questions that do not need an ADR: AQ4, AQ6, AQ7, AQ8, AQ11, and AQ12.

The result is `adr-not-required` for these six candidate decisions. For AQ4, AQ6, AQ7, and AQ8, ADR-005 sets the constraints, and the implementation chooses the mechanism inside them.

## Candidate decisions considered

| Question | Candidate decision | Significant? | Result | Deliverable that closes it |
| --- | --- | --- | --- | --- |
| AQ4 | How the component name is found with no action by the caller. | No. Rule in ADR-005 decision 7. The mechanism is implementation detail. | No ADR | Implementation and AC01, AC34. |
| AQ6 | How scopes are isolated between asynchronous tasks and threads. | No. Rule in ADR-005 decisions 4 and 5. The language gives the mechanism. | No ADR | Implementation and AC38 to AC41. |
| AQ7 | How the patterns run with an acceptable cost. | No. Constraint in ADR-005 decision 8. | No ADR | Implementation and the tests with hostile text. |
| AQ8 | How an interactive terminal is found and how color works on Windows. | No. Rule in ADR-005 decision 10. | No ADR | Implementation, AC23 to AC26. |
| AQ11 | How the `observability` profile refuses a missing or default Grafana password without an effect on a start without the profile. | No. It is delivery detail in the existing Docker stack. | No ADR | The issue plan, `compose.yml`, and AC63. |
| AQ12 | How the repository detects a direct import of the underlying library outside `elims-utils`. | No. It uses the existing lint tool. | No ADR | The issue plan, the ruff configuration, and AC07. |

## Rationale

**AQ4 to AQ8.** These are implementation choices inside the boundaries that ADR-005 sets: structlog behind the public API, the standard logging module as transport, work that depends on the caller done in the caller thread, a bounded queue for the outputs, and a registry of protected names that accepts additions only. None of them adds a vendor, a framework, a protocol, or a deployment change.

**AQ11. Password guard.** Compose reads every variable of the file, also for services in profiles that are not active. A required-variable check in the file (`${GRAFANA_ADMIN_PASSWORD:?...}`) would therefore stop a start without the profile. It also cannot reject the value `change-me`. The proposed approach is a one-shot guard service in the `observability` profile. It checks the variable inside its own container and exits with an error that names `GRAFANA_ADMIN_PASSWORD`. Grafana waits for it to complete. This adds one small service. It does not create a new tool or a new topology beyond the profile that ADR-006 already changes.

**AQ12. Import check.** The root `pyproject.toml` selects the ruff rules `E, F, I, UP, B, SIM, ASYNC, S, RUF`. The ruff rule for banned imports (`TID251`, banned API) can forbid an import of the library in all Python code and allow it in `packages/elims-utils/src` through a per-file setting. CI already runs `ruff check` over `backend`, `packages`, `scripts`, `docs/hooks.py`, and `.claude/skills`. The tests of the packages are inside `packages`. The issue plan must confirm that the rule also covers the test and script directories. Enabling the rule family adds no tool.

## Existing decisions that apply

- ADR-005 and ADR-006, for the questions that they decide. Both were accepted on 2026-11-28. Both were revised after the product review and accepted again on 2026-11-28 (ADR-005 version 2, ADR-006 version 4).
- No accepted ADR covers logging or the observability stack. ADR-001 to ADR-004 are about the CRUD capability and do not apply.

## Conditions that require reassessment

- AQ4 to AQ8: a choice that needs a new dependency, a new process, or a change of the public API.
- AQ11: a need for more than one guard service, or a secret manager.
- AQ12: a need to scan non-Python files, or a lint tool other than ruff.

## Approval

Approved by Fabien Meyer on 2026-11-28. The owner stated "I approve ADR-005, ADR-006 and the SPEC-002 assessment". The approval covers this assessment only. It does not authorize implementation.

```yaml
context-report:
  input-files: 25
  input-bytes: 82932
  estimated-input-tokens: 20733
  output-bytes: 4404
  estimated-output-tokens: 1101
  exact-context-used: unavailable
```
