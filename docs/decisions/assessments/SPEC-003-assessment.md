---
specification: SPEC-003
title: No-ADR assessment of the architecture questions of SPEC-003
status: approved
assessed_by: Claude Code (assistant), for human approval
assessed_at: 2026-11-29
approved_by: Fabien Meyer
approved_at: 2026-11-29
result: adr-not-required
---

## Assessment

SPEC-003 lists eight architecture questions (AQ1 to AQ8). ADR-005 was accepted on 2026-11-28 for the earlier, larger scope of PRD-002 and SPEC-002. ADR-005 decisions 1 to 4 and 6 already decide AQ1, AQ2, AQ3, and AQ5 for the behavior that SPEC-003 keeps. The owner confirmed the queue size (AQ8) on 2026-11-28. The other questions are implementation detail inside those decisions.

**Version 2, 2026-11-29.** SPEC-003 version 2 was approved on 2026-11-29 after the product review of 2026-11-28. This version re-checks AQ3 and AQ5 against it. SPEC-003 now has the rules ST08 (the start step changes the root logger only) and ST09 (loggers that do not propagate stay outside the pipeline). F01 now limits the report to once for each output in each run of the process. The result does not change.

**Version 3, 2026-11-29.** SPEC-003 version 3 answers the second product review. It names the paths that the change may touch (AD02, AD03), lets the tests of `elims-utils` import the library (K01), and writes UTF-8 whatever the stream encoding (E01). This version re-checks AQ6 and the consequences against it. None of these changes is an architecture decision. The result does not change.

The result is `adr-not-required` for SPEC-003. This assessment adopts the applicable decisions of ADR-005 for SPEC-003. It does not edit ADR-005 and does not accept or change any decision of ADR-005 that SPEC-003 does not use.

## Candidate decisions considered

| Question | Candidate decision | Significant? | Result | Closed by |
| --- | --- | --- | --- | --- |
| AQ1 | Underlying logging library: structlog, hidden behind the public API. | Yes. A hidden but major dependency. | Governed by ADR-005 decision 1. No new ADR. | ADR-005 decision 1, AC01, AC25. |
| AQ2 | A required runtime dependency of `elims-utils`, with the range `>=25.5,<27`. | Yes. Every consumer of `elims-utils` receives it. | Governed by ADR-005 decision 2. No new ADR. | ADR-005 decision 2, AC02, AC28. |
| AQ3 | Standard logging module as transport. No change at import or before the start step. At the start step, the pipeline replaces the handlers of the root logger and the root level becomes `info`. No other logger changes. Loggers that do not propagate stay outside the pipeline. | Yes. Cross-cutting. | Governed by ADR-005 decisions 3 and 4, for the root logger only. No new ADR. The takeover of other loggers that ADR-005 decision 3 allows does not apply (SPEC-003 ST08, ST09). | ADR-005 decisions 3 and 4, AC04, AC05, AC30 to AC34. |
| AQ4 | How the component is found with no action by the caller. | No. Rule in ADR-005 decision 7 and in SPEC-002 assessment AQ4. | No ADR. | Implementation and AC30. |
| AQ5 | Output that never makes the caller wait, one report for each output in each run, bounded queue, exit wait of 5 seconds. | Yes. | Governed by ADR-005 decision 6, which reports a failed write once for each output and each run. How a test adds a second output is implementation detail. | ADR-005 decision 6, AC17 to AC22, AC35. |
| AQ6 | How the repository detects a direct import of the underlying library. | No. It uses the existing lint tool. | No ADR. See the rationale. | The issue plan, the ruff configuration, and AC25. |
| AQ7 | How scopes isolate between tasks and threads. | No. The language gives the mechanism. | No ADR. | Implementation and AC13 to AC16. |
| AQ8 | Queue size. | No. A fixed value. | Owner confirmed 1000 events for each output on 2026-11-28. | ADR-005 decision 6, AC21. |

## Rationale

**Provenance.** `[EXTRACTED]` means that a cited file or a command result supports the claim. `[INFERRED]` means that the claim comes from named premises.

- `[EXTRACTED]` `backend/app/logging.py` line 8 is the only import of `structlog` in `backend`, `packages`, and `scripts`. `uv.lock` resolves structlog 26.1.0, and `backend/pyproject.toml` requires `structlog>=25.5,<27`.
- `[EXTRACTED]` `packages/elims-utils/pyproject.toml` has no runtime dependency (version 1.0.2). `packages/elims-com/pyproject.toml` requires `elims-utils>=1.0,<2`.
- `[EXTRACTED]` `.github/workflows/ci.yml` runs a job with the lowest declared direct versions, a Python 3.14 job, and `scripts/check_wheels.py`.
- `[EXTRACTED]` A run on 2026-11-28 shows that structlog 26.1.0 offers a logger that needs no global configuration (`structlog.wrap_logger`) and a bridge for the standard logging module (`structlog.stdlib.ProcessorFormatter`). `structlog.is_configured()` stays false after the use of a local logger. This supports ADR-005 decision 4.
- `[EXTRACTED]` A run on 2026-11-28 shows the same context behavior as SPEC-003 X04 on Python 3.14.2 and on the free-threaded Python 3.13.3 build with its default setting: `asyncio.create_task` and `asyncio.to_thread` carry the context, and `threading.Thread` and `loop.run_in_executor` do not. SPEC-003 version 2 and later records this evidence for all three interpreters. The Python 3.14 CI job runs AC15.
- `[EXTRACTED]` A test project that used the ruff rule `TID251` (banned API) with per-file ignores on 2026-11-28 reported an import of `structlog` in a `backend/app` module, in `backend/tests`, and in `packages/*/tests`. It did not report the import in `packages/elims-utils/src` or in one named file. The test project was in a scratch folder, not in the repository.
- `[INFERRED]` ADR-005 decisions 5, 8, 9, and 10 (order of protection work, protected names, files, terminal color) do not apply to SPEC-003. They serve the sibling outcomes B, D, and A2. The check that could disprove this: search SPEC-003 for protection, file, or color rules. It has none.
- `[INFERRED]` The statement in ADR-005 that the backend moves in the same release does not apply. The approved PRD-002 puts the backend move in sibling outcome C and forbids adoption before sibling outcome B is approved. The check that could disprove this: PRD-002 contains no requirement about the backend.

**AQ3, version 2.** ADR-005 decision 3 says that one handler on the root logger receives the events of ELIMS code and of every other library. It also says that servers which install their own handlers give them up at configuration. SPEC-003 ST08 and ST09 adopt the first part and not the second. The start step changes the root logger only. Uvicorn, Alembic, and any other logger that has its own handler or does not propagate stay as they are. Their events are not in the pipeline in this release. The takeover of those loggers belongs to sibling outcome C. This is a narrowing of a decision that ADR-005 already accepted, not a new decision.

- `[EXTRACTED]` On 2026-11-29, a run in the repository environment gave one root handler with the structlog formatter for the standard logging module, with no global structlog configuration. A record of a foreign logger became one JSON event. A `debug` record was dropped by the root level `info`. A second logger that had its own handler, its own level, and its own propagation was unchanged.
- `[EXTRACTED]` On 2026-11-29, `uvicorn.config.LOGGING_CONFIG` gave the loggers `uvicorn` and `uvicorn.access` their own handlers with propagation off. The root logger has the level `warning` by default. SPEC-003 records both facts as verified.
- `[INFERRED]` The consequence that an application loses its own root handlers at the start step (SPEC-003 ST08) needs no new decision. ADR-005 lists this as a negative consequence ("the configuration step takes over the handlers of the root logger"). The check that could disprove this: a consumer needs to keep a root handler. None exists today, because no consumer adopts before sibling outcomes B and C (SPEC-003 AD01).

**AQ5, version 2.** The rule that a failed output gives one report in each run, also after a recovery (SPEC-003 F01, OQ11), matches ADR-005 decision 6. It is not a new decision.

**AQ4, AQ7.** ADR-005 sets the boundary: the component comes from the import name or the logger name, and the context lives in a context variable that the caller thread merges. The mechanism is implementation detail.

**AQ5 test output.** AC20 needs a second output. The implementation chooses how a test adds one without a public API. It does not change an interface that a consumer uses.

**AQ6. Import check.** The root `pyproject.toml` selects the ruff rules `E, F, I, UP, B, SIM, ASYNC, S, RUF`. Adding the rule `TID251` with a banned-API entry for `structlog` forbids the import in all Python code that `ruff check` covers (`backend`, `packages`, `scripts`, `docs/hooks.py`, `.claude/skills`). Per-file ignores for `packages/elims-utils/src/**` and `packages/elims-utils/tests/**` allow the library inside the package (SPEC-003 K01, OQ14). A third per-file ignore for `backend/app/logging.py` is the allowed entry of SPEC-003 K01b. Its line carries the comment that sibling outcome C removes it. This adds no tool, and no CI change: the existing `ruff check` step of the `python` job runs the check. K01c states the known limit about dynamic imports.

- `[EXTRACTED]` On 2026-11-29, with ruff 0.17.6 and scratch copies of the root and package configurations, the ignores worked in the root `pyproject.toml`. The check failed for a module in `backend/app`, for `backend/tests`, for the source of another package, and for the tests of `elims-utils` (before OQ14). It passed for `packages/elims-utils/src` and for `backend/app/logging.py`.
- `[EXTRACTED]` In the same run, a `[tool.ruff.lint.per-file-ignores]` table in `packages/elims-utils/pyproject.toml` replaced the root table for that package. The existing `S101` ignore for its tests then stopped working. The ignores must therefore stay in the root `pyproject.toml` (SPEC-003 AD02).

**Consequences that this assessment records.**

- `elims-utils` gets structlog as a required dependency in the release of this change, while no consumer uses the capability until sibling outcome C (SPEC-003 AD01). The packages that depend on `elims-utils`, for example `elims-com`, receive the dependency. The lowest-direct-versions CI job must resolve it with the lower bound `25.5`, and `scripts/check_wheels.py` must pass. Both run with no CI change: the job runs `uv lock` before it syncs, and the script installs the wheels from the package index.
- `[EXTRACTED]` On 2026-11-29, a scratch copy of the workspace with structlog added to `elims-utils` gave a `uv.lock` that differs from the current one only in the `elims-utils` entry (`dependencies` and `requires-dist`). No package was added. The comparison was by content, because the uv on this host (0.6.14) writes an older lock format. The project requires uv 0.13.7 for the real change (SPEC-003 "Compatibility").
- `packages/elims-utils/docs/architecture.md` must change in the implementation: the package owns the logging capability, the application gives the values, and the package does not own application configuration. This is a documentation obligation of the change, and this assessment does not edit the file.
- The release is a minor version of `elims-utils` with a changelog entry (SPEC-003 K03).
- The backend keeps `structlog` as its own dependency until sibling outcome C.

## Existing decisions that apply

| Decision | Applies to SPEC-003? |
| --- | --- |
| ADR-005 decision 1 (structlog) | Yes. |
| ADR-005 decision 2 (required dependency, `>=25.5,<27`) | Yes. The backend part ("the backend removes its own dependency") does not. |
| ADR-005 decision 3 (standard logging module as transport) | In part. It applies to the root logger: one pipeline handler replaces the root handlers, and the root level is `info` (SPEC-003 ST08). The takeover of the handlers of Uvicorn, Alembic, and any other logger does not apply. It belongs to sibling outcome C (SPEC-003 ST09). |
| ADR-005 decision 4 (no global state, own context variable) | Yes. Its statement about framework worker threads belongs to sibling outcome C. |
| ADR-005 decision 5 (order of work) | In part. The context merge in the caller thread applies. The protection part belongs to sibling outcome B. |
| ADR-005 decision 6 (queue and writer for each output, 1000 events, exit wait of 5 seconds) | Yes. |
| ADR-005 decision 7 (components) | In part. The import name and logger name rules apply. The mapping of the backend to `backend` belongs to sibling outcome C. |
| ADR-005 decisions 8, 9, 10 (protection, files, terminal) | No. They belong to sibling outcomes B, D, and A2. |
| ADR-006 (log store, collector, frontend log format) | No. It belongs to sibling outcome E. |
| ADR-001 to ADR-004 | No. They are about the CRUD capability. |

ADR-005 and ADR-006 stay unchanged. The sibling outcomes reassess the decisions that they use when they reach this stage.

## Conditions that require reassessment

- AQ1 to AQ3, AQ5: a change of the underlying library, a need for an optional dependency instead of a required one, or a change of the public API that SPEC-003 describes.
- AQ3: a need to change a logger other than the root logger in this release, or a change of the Uvicorn logging defaults that makes ST09 untrue. AC33 and AC34 detect a change of the standard logging behavior.
- AQ6: a need to scan non-Python files, or a lint tool other than ruff.
- AQ8: a measured need for another queue size.
- A new Python version that changes the context rules of SPEC-003 X04. AC15 detects this in CI.
- The approval of a sibling outcome that changes the decisions that ADR-005 marks as proposals.

## Approval

Fabien Meyer approved version 3 of this assessment on 2026-11-29 with the statement "I approve the SPEC-003 assessment". The approval covers the `adr-not-required` result, the adoption of the applicable ADR-005 decisions for SPEC-003 version 3, and the queue size of 1000 events.

- **Version 1, 2026-11-28.** Fabien Meyer approved it with the statement "I approve the SPEC-003 assessment". The approval covered the `adr-not-required` result, the adoption of the applicable ADR-005 decisions for SPEC-003 version 1, and the queue size of 1000 events.
- **Revision, 2026-11-29 (version 2).** SPEC-003 version 2 changed the standard logging rules (ST05, ST08, ST09) and the report rule (F01). The AQ3 and AQ5 rows, the decision 3 row, the reassessment conditions, and the rationale now match it. The result and the queue size do not change. This reopened the approval.
- **Version 2, 2026-11-29.** Fabien Meyer approved the revised assessment with the statement "I approve the SPEC-003 assessment". The approval covered SPEC-003 version 2.
- **Revision, 2026-11-29 (version 3).** SPEC-003 version 3 changed the allowed change set (AD02, AD03), the check scope (K01), and the output encoding (E01). The AQ6 rationale, the consequences, and the stale statement about the context evidence (product review finding N4) now match it. The result and the queue size do not change. This reopened the approval.
- **Version 3, 2026-11-29.** Fabien Meyer approved the revised assessment with the statement "I approve the SPEC-003 assessment".

ADR-005 and ADR-006 stay unchanged. The approval of this assessment does not change them and does not authorize implementation.

**Final product-package approval, 2026-11-29.** Fabien Meyer gave final approval to the complete product package with the explicit statement "I give final approval to the PRD-002 product package". The package is `docs/product/requirements/draft/PRD-002-shared-logging-wrapper.md`, `docs/specifications/approved/SPEC-003-shared-logging-core.md` (version 3), and this assessment (version 3). The approval followed the third product review of 2026-11-29, which returned `pass` with no blocking finding. The approval does not authorize implementation. The next stage is `/04-delivery-planning-issue-shaper` with the three package paths.

```yaml
context-report:
  input-files: 3
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 15954
  estimated-output-tokens: 3989
  exact-context-used: unavailable
```
