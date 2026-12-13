---
id: ISSUE-PLAN-001
title: Shared logging rules for ELIMS components
status: proposed
owner: Fabien Meyer
created: 2026-12-07
updated: 2026-12-09
approved_by: null
approved_at: null
related_prd: PRD-001
related_specifications: [SPEC-001]
related_decisions: [ADR-001]
product_review: pass
issue_review: pending
github_repository: FabienMeyer/elims
github_publication: pending
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
planned_labels: [rdy-to-implement]
related_change_brief: docs/product/changes/CHANGE-001/brief.md
policy_version: 1.5.0
workflow_profile: critical
---

## Delivery outcome

All ELIMS Python components share one set of logging rules. The frontend sends a
correlation identifier that the backend validates and logs. Production processes write
JSON log events, also when they fail. A repository check blocks a pull request that
contains a credential, personal data, or another forbidden value in a log event. One
document states the rules.

The product review returned `pass` on 2026-12-07 for PRD-001 (`7ed0ed80`), SPEC-001
(`c2a89bf3`), ADR-001 (`cbde316d`), the CHANGE-001 brief (`175d91ca`), and the threat
model (`3c7f24db`). The owner gave final approval of the package on 2026-12-07. The
package uses policy 1.5.0 and profile `critical`. Policy 1.6.0 gives the same profile and
the same evidence for this change (CHANGE-001 brief).

## Main tracking issue

### Title

`[tracking] Shared logging rules for ELIMS components`

### Body

- **Outcome:** all ELIMS Python components share one set of logging rules. The frontend sends a correlation identifier that the backend validates and logs. Production processes write JSON log events, also when they fail. A repository check blocks a pull request that contains a credential, personal data, or another forbidden value in a log event. One document states the rules. This issue contains no implementation work.
- **Labels:** `type:tracking`, `area:repository`.
- **Product package:** PRD-001, SPEC-001, ADR-001, the CHANGE-001 brief and threat model.
- **Children:** ISSUE-001 to ISSUE-012.
- **Owner steps (no agent action).** The owner completes these steps in this order before the publication of the issues:
  1. Create the `RELEASE_PLEASE_TOKEN` Actions secret (fine-grained, this repository only), so that CI runs on release pull requests (`docs/operations/releases.md`).
  2. Add `ci-ok` to the required status checks of the `main` ruleset. ISSUE-011 verifies this step (AC-33).
- **Closes** when all children are closed as completed.

## Issue hierarchy

```text
ISSUE-000 [tracking] Shared logging rules for ELIMS components
|-- ISSUE-001 [backend] Write backend and library logs as JSON events
|-- ISSUE-002 [backend] Replace X-Request-ID with a validated X-Correlation-ID
|-- ISSUE-003 [frontend] Send one correlation identifier for each user action
|-- ISSUE-004 [cli] Write CLI log events as JSON to standard error
|-- ISSUE-005 [backend] Report a failed backend start as one failure event
|-- ISSUE-006 [backend] Report a failed migration as one failure event
|-- ISSUE-007 [cli] Report a failed CLI command as one failure event
|-- ISSUE-008 [ci] Report forbidden data in log events
|-- ISSUE-009 [ci] Report forbidden log fields in source code
|-- ISSUE-010 [ci] Check the log events of all Python tests
|-- ISSUE-011 [ci] Require the logging check before merge
`-- ISSUE-012 [docs] Publish the logging rules document
```

The hierarchy has one level below the main issue. No child tracking issue is necessary.

## Acceptance-criteria traceability

| Acceptance criterion | Primary leaf issue | Supporting issues | Coverage |
| --- | --- | --- | --- |
| AC-01 | ISSUE-012 | ISSUE-008, ISSUE-011 | Covered |
| AC-02 | ISSUE-012 | ISSUE-008 | Covered |
| AC-03 | ISSUE-010 | ISSUE-008 | Covered |
| AC-04 | ISSUE-010 | ISSUE-008 | Covered |
| AC-05 | ISSUE-010 | ISSUE-008 | Covered |
| AC-06 | ISSUE-012 | ISSUE-008 | Covered |
| AC-07 | ISSUE-009 | ISSUE-008, ISSUE-010 | Covered |
| AC-08 | ISSUE-008 | ISSUE-010 | Covered |
| AC-09 | ISSUE-008 | ISSUE-010 | Covered |
| AC-10 | ISSUE-009 | ISSUE-008 | Covered |
| AC-11 | ISSUE-008 | ISSUE-010 | Covered |
| AC-12 | ISSUE-001 | ISSUE-002 | Covered |
| AC-13 | ISSUE-003 | None | Covered |
| AC-14 | ISSUE-003 | None | Covered |
| AC-15 | ISSUE-003 | ISSUE-002 | Covered |
| AC-16 | ISSUE-002 | None | Covered |
| AC-17 | ISSUE-005 | ISSUE-001 | Covered |
| AC-18 | ISSUE-006 | ISSUE-001, ISSUE-005 | Covered |
| AC-19 | ISSUE-004 | ISSUE-001 | Covered |
| AC-20 | ISSUE-011 | ISSUE-009, ISSUE-010 | Covered |
| AC-21 | ISSUE-009 | ISSUE-008 | Covered |
| AC-22 | ISSUE-010 | ISSUE-009 | Covered |
| AC-23 | ISSUE-009 | ISSUE-008 | Covered |
| AC-24 | ISSUE-008 | ISSUE-010 | Covered |
| AC-25 | ISSUE-006 | ISSUE-001, ISSUE-005 | Covered |
| AC-26 | ISSUE-009 | ISSUE-008, ISSUE-010 | Covered |
| AC-27 | ISSUE-002 | ISSUE-001 | Covered |
| AC-28 | ISSUE-002 | None | Covered |
| AC-29 | ISSUE-002 | ISSUE-001 | Covered |
| AC-30 | ISSUE-004 | ISSUE-001 | Covered |
| AC-31 | ISSUE-011 | ISSUE-001 to ISSUE-010, ISSUE-012 | Covered |
| AC-32 | ISSUE-002 | None | Covered |
| AC-33 | ISSUE-011 | None | Covered |
| AC-34 | ISSUE-003 | None | Covered |
| AC-35 | ISSUE-005 | ISSUE-001 | Covered |
| AC-36 | ISSUE-006 | ISSUE-001, ISSUE-005 | Covered |
| AC-37 | ISSUE-007 | ISSUE-004, ISSUE-005 | Covered |
| AC-38 | ISSUE-005 | ISSUE-006 | Covered |
| AC-39 | ISSUE-005 | ISSUE-006, ISSUE-007 | Covered |

All 39 criteria have one primary leaf. ISSUE-008 is primary for AC-08, AC-09, and AC-11
with synthetic events. ISSUE-010 completes their end-to-end cases: the session fails with a
non-zero exit status. ISSUE-005 is primary for AC-38 and AC-39 and completes their backend
cases. ISSUE-006 completes the migration cases, and ISSUE-007
completes the CLI case. Each of these leaves has its cases as completion criteria.

## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-001 | None | It creates the pipeline that other leaves use. |
| ISSUE-002 | ISSUE-001 | Uses the pipeline and changes the same files. |
| ISSUE-003 | ISSUE-002 | The backend must use the identifier for the system validation. |
| ISSUE-004 | ISSUE-001 | Uses the host pipeline. |
| ISSUE-005 | ISSUE-002, ISSUE-010 | Uses the pipeline and changes a file of the first dependency. Changes the host module of `elims-utils` after the capture point of the second dependency. |
| ISSUE-006 | ISSUE-005 | Uses the failure handler and changes the same Compose files. |
| ISSUE-007 | ISSUE-004, ISSUE-005 | Uses the test-only command of the first dependency and the failure handler of the second. |
| ISSUE-008 | None | Its tests use synthetic events, so it does not need the pipeline. |
| ISSUE-009 | ISSUE-008 | Uses the rule catalogue and the report. |
| ISSUE-010 | ISSUE-001, ISSUE-009 | Installs the pipeline of the first dependency. A migration in a test must not break the capture. The second dependency supplies the check and the markers. |
| ISSUE-011 | ISSUE-010, ISSUE-012 | The job runs the guard tests of the first dependency and the consistency test of the second. |
| ISSUE-012 | ISSUE-010 | Changes the same tool. The consistency test reads the catalogue. |

The order has these sequences. There is no cycle.

- Backend: ISSUE-001, ISSUE-002, ISSUE-005 (also after ISSUE-010), ISSUE-006.
- Frontend: ISSUE-003 after ISSUE-002.
- CLI: ISSUE-004 after ISSUE-001, then ISSUE-007 after ISSUE-004 and ISSUE-005.
- Logging check: ISSUE-008, ISSUE-009, ISSUE-010 (also after ISSUE-001), ISSUE-012, ISSUE-011.

The human approval of this plan authorizes every label wave. The publisher adds no
`rdy-to-implement` label. After the plan reaches `main`, the label-wave workflow adds it to
the first wave, ISSUE-001 and ISSUE-008, and later to each leaf whose dependencies are
complete. When all dependencies of a later leaf close as completed, the
label-wave workflow adds `rdy-to-implement` to it without a further approval.

## Parallel ownership

Two leaves that share a resource always have a dependency path between them. This is
necessary, because the label-wave workflow does not compare a new leaf with a leaf that is
in delivery.

| Issue | Exclusive resources or boundaries | Rationale |
| --- | --- | --- |
| ISSUE-001 | `backend/app/logging.py`, `backend/app/application.py`, `backend/app/alembic/env.py`, `backend/alembic.ini`, `backend/pyproject.toml`, `packages/elims-utils`, `docs/packages/architecture.md`, `uv.lock`, `docs/operations/command-reference.md`, `backend/tests/test_security.py` | The host pipeline and its first host. |
| ISSUE-002 | `backend/app/logging.py`, `backend/app/application.py`, `backend/tests/test_security.py` | The request middleware and its tests. |
| ISSUE-003 | `frontend/src`, `frontend/tests`, `frontend/docs/architecture.md` | Frontend files only. |
| ISSUE-004 | `packages/elims-cli`, `uv.lock` | The CLI package and its new dependency. |
| ISSUE-005 | `backend/app/config.py`, `backend/app/application.py`, `backend/Dockerfile`, `backend/pyproject.toml`, `compose.yml`, `compose.production.yml`, `packages/elims-utils`, `backend/docs/configuration.md`, `docs/operations/command-reference.md` | The server entry point, the failure handler, and the start command. |
| ISSUE-006 | `backend/app/alembic/env.py`, `backend/pyproject.toml`, `compose.yml`, `compose.production.yml`, `docs/operations/command-reference.md` | The migration entry point and its start command. |
| ISSUE-007 | `packages/elims-cli` | The CLI package. |
| ISSUE-008 | `scripts/logging_check`, `pyproject.toml` | The check tool and its test configuration. |
| ISSUE-009 | `scripts/logging_check` | The check tool. |
| ISSUE-010 | `scripts/logging_check`, `pyproject.toml`, `conftest.py`, `packages/elims-utils` | The check tool, the root pytest session, and the capture point in the host module of `elims-utils`. |
| ISSUE-011 | `.github/workflows/ci.yml`, `docs/operations/workflow-reference.md`, `github:main-ruleset` | The CI workflow and the merge gate. |
| ISSUE-012 | `docs/contributing`, `docs/index.md`, `mkdocs.yml`, `scripts/logging_check` | The rules document, its navigation, and the consistency test. |

ISSUE-PLAN-002 (record operations) changes some of the same files, for example
`uv.lock`, `compose.yml`, `.github/workflows/ci.yml`, `backend/app/config.py`, and
`backend/app/alembic/env.py`. The label-wave workflow does not compare two plans. If both
plans are in delivery, the pull request that is second must include `main` and pass its
checks again.

## Issue drafts

### ISSUE-001: [backend] Write backend and library logs as JSON events

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** All stdlib records of the backend process become JSON log events, third-party records included. Each event contains `component`, `level`, and `timestamp`. An error event contains `error_type` and stack frames, and no exception message. Packages log with stdlib `logging` only.
- **PRD requirements:** PR-02, PR-03, PR-04, PR-05, PR-06, PR-07, PR-09, PR-10
- **Specification acceptance criteria:** Primary: AC-12. Supporting: AC-03 and AC-27 (fields), AC-17 and AC-25 (output of uvicorn and Alembic, completed by ISSUE-005 and ISSUE-006).
- **Included scope:** The `logging` extra of `elims-utils` and its host module (ADR-001 D1, D2); backend adoption; component derivation; `library_record` events; LR-17, LR-17a, LR-17b; the home-folder path replacement; the minimum level and the SQLAlchemy level; `error_type` for an exception object as record text; the update of `docs/packages/architecture.md`; the dependency test for domain packages; the update of the query-string test in `backend/tests/test_security.py`, because the pipeline now writes the `httpx2` request record of the test client; the removal of `fileConfig` from `backend/app/alembic/env.py`, which configures the host pipeline when the process has none (D7).
- **Excluded scope:** Correlation identifier and header (ISSUE-002); the failure handler and the entry points (ISSUE-005, ISSUE-006); CLI (ISSUE-004); the logging check (ISSUE-008 to ISSUE-011).
- **Dependencies:** None
- **ADR constraints:** D1, D2, and the `env.py` rule of D7. `elims-utils[logging]` is an optional extra. `elims-utils` without the extra and the domain packages do not depend on structlog.
- **Completion criteria:**
  - AC-12 passes: `request_failed` has `error_type`, no message, and only module-or-relative-path, function, and line frames.
  - Importing the host module without the extra gives an error that names `elims-utils[logging]` (ADR-001, Risks).
  - A test confirms that no domain package depends on `elims-utils[logging]` or structlog.
  - A test confirms component derivation for the backend and for a package logger.
  - A test confirms that a third-party record is a `library_record` event with `component` `elims-backend` and a `logger` field.
  - In `production`, a third-party record at level `error` or `critical` has no `message` field (LR-17a).
  - In `development` and `test`, a third-party record at level `error` keeps its text, and the home folder path becomes `~` (LR-17b).
  - A third-party record whose text is an exception object contains `error_type`.
  - A test confirms frame rendering and stream selection for the backend.
  - A test confirms that SQLAlchemy does not log SQL parameters.
  - A test confirms that a host process stops at startup when the pipeline cannot start (ADR-001, Verification).
  - A migration in a test does not replace the root handlers and does not disable a logger.
  - The query-string test of `backend/tests/test_security.py` selects the `http_request` event. It asserts that no ELIMS event contains the query string, the body, or the token. Until ISSUE-010 detaches `httpx2`, the `httpx2` record is test-only output.
  - Existing backend tests pass with the new pipeline.
- **Verification evidence:**
  - **Focused tests:** Tests for each completion criterion.
  - **Regression tests:** The complete root pytest session passes. The CI job `backend-mariadb` passes.
  - **System validation:** The Compose stack starts as in the CI `stack` job, and `scripts/smoke.py` passes.
  - **Security review:** Review exception rendering and library text with a canary secret in an exception message, and the home folder path.
  - **Rollback validation:** Revert the leaf on a local branch. The backend tests pass.
  - **Operational validation:** Run the `backend` and `migrate` services of `compose.production.yml`. The backend events and the Alembic records are JSON on standard output.
  - **Documentation review:** Review `docs/packages/architecture.md` against the implementation.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `backend/app/logging.py`, `backend/app/application.py`, `backend/app/alembic/env.py`, `backend/alembic.ini`, `backend/pyproject.toml`, `packages/elims-utils`, `docs/packages/architecture.md`, `uv.lock`, `docs/operations/command-reference.md`, `backend/tests/test_security.py`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-001/delivery-receipt.md`
- **Planned labels:** type:feature, area:backend, area:utils, risk:high, workflow:critical, impact:operations, impact:privacy, rdy-to-implement
- **Documentation impact:** Update `docs/packages/architecture.md` for the new content of `elims-utils`. State in `docs/operations/command-reference.md` that the output of `alembic ... --sql` contains log events.
- **Migration and rollout impact:** No data migration. `elims-utils` gets a new minor version through the next synchronized release.
- **Security and privacy impact:** Removes exception messages from error events and library errors in production. Keeps credentials and personal data out of library records (LR-17b).
- **Assumptions and accepted risks:** [ACCEPTED-RISK] Threat T-04 of the CHANGE-001 threat model (plain text outside the pipeline) is not controlled here.
- **Size-gate result:** `pass`

### ISSUE-002: [backend] Replace X-Request-ID with a validated X-Correlation-ID

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The backend accepts only a valid version 4 UUID in `X-Correlation-ID`, creates one when it is missing or invalid, binds it to each backend event of the request, and returns it in the response header, errors included.
- **PRD requirements:** PR-02, PR-08
- **Specification acceptance criteria:** Primary: AC-16, AC-27, AC-28, AC-29, AC-32. Supporting: AC-12 (`request_failed` contains the correlation identifier); AC-15 (system validation of ISSUE-003).
- **Included scope:** Strict header validation (RFC 9562 variant, one header only); the `invalid_correlation_id` warning without the value; rename `X-Request-ID` to `X-Correlation-ID` and `request_id` to `correlation_id`; update of `backend/tests/test_security.py`; CORS preflight test; a description of the rename in the pull request.
- **Excluded scope:** Frontend request header (ISSUE-003). Correlation for CLI runs.
- **Dependencies:** ISSUE-001
- **ADR constraints:** Routine boundaries of ADR-001. `allow_headers=["*"]` stays. No `expose_headers`.
- **Completion criteria:**
  - AC-16, AC-27, AC-28, AC-29, and AC-32 pass.
  - The backend returns the correlation identifier on success and on error responses.
  - An uppercase version 4 UUID is accepted and appears in lowercase in the events and the response header.
  - A request without the header gives no `invalid_correlation_id` event.
  - A well-formed version 1 UUID and the nil UUID are invalid.
  - The pull request body and the backend documentation describe the rename.
  - No log event contains the received invalid value or its length.
- **Verification evidence:**
  - **Focused tests:** Backend tests for each criterion.
  - **Regression tests:** The complete root pytest session passes. The CI job `backend-mariadb` passes.
  - **System validation:** The Compose stack starts as in the CI `stack` job, and `scripts/smoke.py` passes. A request through the proxy with a valid header gets the same value in the response and in the backend events.
  - **Security review:** Review the header validation for log injection and for identifiers of a device.
  - **Rollback validation:** Revert the leaf on a local branch. The backend handles requests with and without `X-Correlation-ID` without error.
  - **Operational validation:** Run the `backend` service of `compose.production.yml`. The events of one request contain the same `correlation_id`.
  - **Documentation review:** Review the backend documentation of the header and the rename.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `backend/app/logging.py`, `backend/app/application.py`, `backend/tests/test_security.py`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-002/delivery-receipt.md`
- **Planned labels:** type:feature, area:backend, risk:high, workflow:critical, impact:breaking, impact:privacy, rdy-to-implement
- **Documentation impact:** The backend documentation lists the header and the rename.
- **Migration and rollout impact:** No data migration. The rename breaks a client that reads `X-Request-ID`. No known client uses it. On 2026-12-07, the owner decided to release the rename in a minor version. This is an exception to the title rule of `docs/contributing/issues-and-branches.md`: the title has no `!`, and the commit has no `BREAKING CHANGE:` footer. ADR-001 also expects a minor version. The label `impact:breaking` keeps the effect visible.
- **Security and privacy impact:** Header validation prevents log injection and device-bound identifiers. The identifier is not used for authentication or authorization.
- **Assumptions and accepted risks:** Threat T-11 of the CHANGE-001 threat model stays a medium risk: an invalid header adds at most one event (AC-16). Run `git grep` for `X-Request-ID` and `request_id` again when the leaf starts.
- **Size-gate result:** `pass`

### ISSUE-003: [frontend] Send one correlation identifier for each user action

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The frontend API client creates a random version 4 UUID for each action, sends it in `X-Correlation-ID`, and shares it across all requests of the action and across automatic retries. A later fetch gets a new one.
- **PRD requirements:** PR-08
- **Specification acceptance criteria:** Primary: AC-13, AC-14, AC-15, AC-34. Supporting: AC-16 and AC-29 (backend behavior, ISSUE-002).
- **Included scope:** The change of the API client in `frontend/src/lib/api.ts`; one identifier for each fetch, which its retries share through the abort signal; the fallback to `crypto.getRandomValues()` in a non-secure context; Vitest tests; a Playwright test with the production bundle and a mocked API; the Compose stack journey of AC-15.
- **Excluded scope:** Frontend log events (frontend-diagnostics PRD). A check for TypeScript.
- **Dependencies:** ISSUE-002
- **ADR constraints:** Routine boundaries of ADR-001: one identifier for each fetch, tied to its abort signal.
- **Completion criteria:**
  - AC-13, AC-14, AC-15, and AC-34 pass.
  - When `crypto.randomUUID` is not available, the fallback creates a version 4 UUID with the RFC 9562 variant.
  - 100% of backend events for the health request in the Compose stack contain the identifier that the browser sent.
- **Verification evidence:**
  - **Focused tests:** Vitest tests for AC-14 and AC-34.
  - **Regression tests:** The frontend lint, unit tests, build, and all Playwright tests pass.
  - **System validation:** AC-15 in the Compose stack with a browser.
  - **Browser validation:** Playwright with the production bundle and a mocked API (AC-13, AC-34).
  - **Security review:** Review that the identifier is random and does not come from a user, session, or device.
  - **Rollback validation:** Revert the leaf on a local branch. The frontend without the header works with the backend, which creates the identifier.
  - **Operational validation:** In the stack, the built frontend image sends the header through Nginx, and the content security policy reports no violation.
  - **Documentation review:** Review the frontend documentation of the API client.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:medium`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile, with the browser validation that SPEC-001 adds.
- **Exclusive resources or boundaries:** `frontend/src`, `frontend/tests`, `frontend/docs/architecture.md`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-003/delivery-receipt.md`
- **Planned labels:** type:feature, area:frontend, risk:medium, workflow:critical, rdy-to-implement
- **Documentation impact:** Update `frontend/docs/architecture.md`, which describes `src/lib/api.ts`, for the correlation header.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The identifier must not come from a user, session, or device identifier (LR-13).
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`

### ISSUE-004: [cli] Write CLI log events as JSON to standard error

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The CLI writes `cli_started` as a JSON log event on standard error, keeps standard output for command results, and reports an invalid `ENVIRONMENT` with one `invalid_environment` warning.
- **PRD requirements:** PR-09, PR-11
- **Specification acceptance criteria:** Primary: AC-19, AC-30. Supporting: AC-03 (fields).
- **Included scope:** The CLI host entry point; the dependency on `elims-utils[logging]`; `cli_started` at `info` for a command, and none for `--help` or a usage error; `invalid_environment`; a test-only command in the CLI test suite, which the released CLI does not contain; subprocess tests for standard output and standard error.
- **Excluded scope:** CLI failure events and usage handling (ISSUE-007).
- **Dependencies:** ISSUE-001
- **ADR constraints:** D1, D2. LR-16: log events only on standard error. The format in `development` and `test` stays JSON until the sibling PRD.
- **Completion criteria:**
  - AC-19 and AC-30 pass.
  - `cli_started` contains `component` with the value `elims-cli`.
  - A third-party record in the CLI process is a `library_record` event with `component` `elims-cli` and a `logger` field.
  - An error event of the CLI contains `error_type` and stack frames with only a module or relative path, a function, and a line.
  - An invalid `ENVIRONMENT` gives exactly one `invalid_environment` warning, and no line contains the value.
  - `--help`, no command, and an unknown command write no log event.
  - `elims-cli` requires `elims-utils[logging]` at or above the first version that has the `logging` extra.
  - The test-only command is not in the released package.
- **Verification evidence:**
  - **Focused tests:** CLI tests and subprocess tests for AC-19 and AC-30.
  - **Regression tests:** The complete root pytest session passes. The CI job `packages` and `scripts/check_wheels.py` pass.
  - **System validation:** Install the built wheels in a clean environment. `elims --help` works, and the test-only command writes `cli_started` only on standard error.
  - **Security review:** Review that no event contains command arguments or the invalid `ENVIRONMENT` value.
  - **Rollback validation:** Revert the leaf on a local branch. The wheels build, and the CLI tests pass.
  - **Operational validation:** Run the installed CLI with `ENVIRONMENT` set to `production`, set to an invalid value, and not set. Each log line is JSON.
  - **Documentation review:** Review the CLI documentation of the log stream.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `packages/elims-cli`, `uv.lock`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-004/delivery-receipt.md`
- **Planned labels:** type:feature, area:cli, risk:high, workflow:critical, rdy-to-implement
- **Documentation impact:** The CLI README states where log events go.
- **Migration and rollout impact:** `elims-cli` gains a runtime dependency on `elims-utils[logging]`. It ships in the next synchronized release.
- **Security and privacy impact:** `cli_started` contains no command arguments, because they can contain credentials.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`

### ISSUE-005: [backend] Report a failed backend start as one failure event

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The backend container starts through an ELIMS entry point. In production, a backend that stops because of a startup failure, an uncaught exception, or a port in use writes exactly one `process_failed` event. The event contains the real `error_type`. For invalid settings, it also contains their names in `invalid_settings`. In development and test, the backend shows the full error.
- **PRD requirements:** PR-05, PR-06, PR-07, PR-09, PR-10
- **Specification acceptance criteria:** Primary: AC-17, AC-35, AC-38, AC-39. Supporting: AC-18 and AC-25 (ISSUE-006).
- **Included scope:** The failure handler in `elims-utils` (standard library only); the backend entry point, which calls uvicorn through its Python API (`log_config=None`, access log off, WebSocket support off); `ENVIRONMENT` read from the variable and from `.env`; the cause of a startup failure and of a port in use; the `invalid_settings` names, including the cross-setting rule of `validate_production`; LR-18 to LR-18e; the start command in `backend/Dockerfile` and in the `backend` service; the subprocess tests; the test that the entry point disables WebSockets.
- **Excluded scope:** Migrations (ISSUE-006). The CLI (ISSUE-007). Failures before the first ELIMS code runs.
- **Dependencies:** ISSUE-002, ISSUE-010
- **ADR constraints:** D7. The handler uses only the standard library and is outside the `logging` extra. Rollback of D7: roll back the backend image and the Compose file together.
- **Completion criteria:**
  - AC-17, AC-35, AC-38, and AC-39 (backend part) pass.
  - When the host pipeline cannot start, the process writes exactly one failure event and stops (ADR-001, Verification).
  - The startup-failure case of AC-35 and the cases of AC-38 also pass in the built backend image.
  - A test confirms that the backend entry point starts uvicorn without WebSocket support.
  - For a port in use, `error_type` is the type of the logged exception and not `SystemExit`.
  - Each case of AC-38 (a) to (f) lists exactly the expected names.
  - A `DATABASE_URL` that passes validation but has a driver that does not exist gives `error_type` and no `invalid_settings`.
  - `ENVIRONMENT=development` set only in `.env` shows the full error.
- **Verification evidence:**
  - **Focused tests:** Subprocess tests for each criterion.
  - **Regression tests:** The complete root pytest session passes. The CI job `backend-mariadb` passes.
  - **System validation:** The Compose stack starts as in the CI `stack` job, and `scripts/smoke.py` passes. The backend starts through the new entry point.
  - **Security review:** Review the failure output with a canary secret, and the `invalid_settings` names without values.
  - **Rollback validation:** Revert the leaf on a local branch. Build the earlier image. It starts with the earlier Compose file.
  - **Operational validation:** Run the `backend` service of `compose.production.yml` (AC-17). Run the startup-failure case of AC-35 and the cases of AC-38 in the built backend image.
  - **Documentation review:** Review `backend/docs/configuration.md` and `docs/operations/command-reference.md`.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `backend/app/config.py`, `backend/app/application.py`, `backend/Dockerfile`, `backend/pyproject.toml`, `compose.yml`, `compose.production.yml`, `packages/elims-utils`, `backend/docs/configuration.md`, `docs/operations/command-reference.md`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-005/delivery-receipt.md`
- **Planned labels:** type:feature, area:backend, area:utils, area:infrastructure, risk:high, workflow:critical, impact:operations, rdy-to-implement
- **Documentation impact:** Update `backend/docs/configuration.md` and `docs/operations/command-reference.md` for the new start commands.
- **Migration and rollout impact:** The start command of the `backend` container changes. No data migration.
- **Security and privacy impact:** No exception message or setting value in production. Credentials stay out of development output (AC-39).
- **Assumptions and accepted risks:** [UNVERIFIED] The failure output is the same on the Python version of the production image (3.15) as in the CI `test` job (3.13). This leaf verifies it in the built backend image. If it is false, a failed production start can write an exception message or plain text.
- **Size-gate result:** `pass`

### ISSUE-006: [backend] Report a failed migration as one failure event

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The `migrate` container starts through an ELIMS entry point, writes Alembic records as JSON, and writes one `process_failed` event with the real cause when the database is unreachable or the revision is unknown.
- **PRD requirements:** PR-09, PR-10
- **Specification acceptance criteria:** Primary: AC-18, AC-25, AC-36. Supporting: AC-38 and AC-39 (migration cases).
- **Included scope:** The migration entry point; the command of the `migrate` service; the operational validation sample of the production services, with one run that succeeds and one that fails.
- **Excluded scope:** The backend server entry point (ISSUE-005). The removal of `fileConfig` (ISSUE-001).
- **Dependencies:** ISSUE-005
- **ADR constraints:** D7. ISSUE-001 already removed `fileConfig`.
- **Completion criteria:**
  - AC-18, AC-25, and AC-36 pass.
  - Each case of AC-38 (a) to (f) passes for the migration entry point.
  - AC-39 passes for a migration: an unreachable database, an invalid setting, and `ENVIRONMENT=development` only in `.env`.
  - 100% of the lines in the production sample parse as one JSON object, and 0 lines contain forbidden data.
- **Verification evidence:**
  - **Focused tests:** Subprocess tests for each criterion.
  - **Regression tests:** The complete root pytest session passes. The CI job `backend-mariadb` passes.
  - **System validation:** The Compose stack starts as in the CI `stack` job, and `scripts/smoke.py` passes. The `migrate` service completes through the new entry point.
  - **Security review:** Review the failure output. No line contains the database password.
  - **Rollback validation:** Revert the leaf on a local branch. Build the earlier image. Its migration runs with the earlier Compose file.
  - **Operational validation:** The production samples of AC-18, AC-25, and AC-36, with one run that succeeds and one that fails.
  - **Documentation review:** Review `docs/operations/command-reference.md`.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `backend/app/alembic/env.py`, `backend/pyproject.toml`, `compose.yml`, `compose.production.yml`, `docs/operations/command-reference.md`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-006/delivery-receipt.md`
- **Planned labels:** type:feature, area:backend, area:infrastructure, risk:high, workflow:critical, impact:operations, rdy-to-implement
- **Documentation impact:** Update `docs/operations/command-reference.md` for the migration start command.
- **Migration and rollout impact:** The command of the `migrate` container changes. Direct `alembic` commands in development keep working and write pipeline events. No schema change.
- **Security and privacy impact:** No database password in any line of the failure sample.
- **Assumptions and accepted risks:** [ACCEPTED-RISK] Threat T-04 of the CHANGE-001 threat model. The production sample of AC-18 is its detection.
- **Size-gate result:** `pass`

### ISSUE-007: [cli] Report a failed CLI command as one failure event

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** When a CLI command raises an exception in production, the CLI writes exactly one `process_failed` event on standard error, stops with a non-zero status, and keeps usage messages as plain command output.
- **PRD requirements:** PR-09, PR-11
- **Specification acceptance criteria:** Primary: AC-37. Supporting: AC-39 (CLI part).
- **Included scope:** The CLI use of the failure handler; Typer exception display off; subprocess tests with a canary secret; the display of the cause in development.
- **Excluded scope:** Backend failures (ISSUE-005, ISSUE-006). A rule for Ctrl+C and deliberate `typer.Exit` codes, which a later CLI command must define.
- **Dependencies:** ISSUE-004, ISSUE-005
- **ADR constraints:** D7. A CLI usage message is command output, and the handler does not change it.
- **Completion criteria:**
  - AC-37 passes, and the CLI part of AC-39 passes.
  - A usage error stays plain command output on standard error and writes no failure event.
  - Standard output contains no log event, and no line contains the canary secret.
- **Verification evidence:**
  - **Focused tests:** Subprocess tests for AC-37 and for the CLI part of AC-39.
  - **Regression tests:** The complete root pytest session passes. The CI job `packages` and `scripts/check_wheels.py` pass.
  - **System validation:** Install the built wheels in a clean environment. A failing test-only command and a usage error give the specified output.
  - **Security review:** Review the failure output with a canary secret.
  - **Rollback validation:** Revert the leaf on a local branch. The wheels build, and the CLI tests pass.
  - **Operational validation:** Run the installed CLI in `production` with a failing test-only command. Each line on standard error is JSON.
  - **Documentation review:** Review the CLI documentation of failures.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `packages/elims-cli`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-007/delivery-receipt.md`
- **Planned labels:** type:feature, area:cli, risk:high, workflow:critical, rdy-to-implement
- **Documentation impact:** The CLI README states the failure behavior.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** No exception message in production output.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`

### ISSUE-008: [ci] Report forbidden data in log events

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** A repository tool evaluates log events against the rule catalogue and reports each finding with its rule, class, and location, never with the forbidden value. Blocking rules fail the check. LR-02 to LR-05 are report-only.
- **PRD requirements:** PR-05, PR-06, PR-07, PR-12, QE-01, QE-02, QE-03
- **Specification acceptance criteria:** Primary: AC-08, AC-09, AC-11, AC-24. Supporting: AC-01, AC-02, AC-06 (rules document); AC-03, AC-04, AC-05 (rules that ISSUE-010 runs); AC-07, AC-21 (event items of the reference set); AC-10, AC-23 (catalogue of the scanner).
- **Included scope:** The code in `scripts/` that holds the rule catalogue: identifiers, finding classes, forbidden field names, patterns, and the LR-08a exceptions. The catalogue also holds the LR-17b exception. In `development` and `test`, LR-11c and LR-11d do not apply to the `message` field of a third-party record at level `error` or `critical`. LR-07 to LR-10 still apply to it. Also included: the evaluator; the report; the permitted reference set and the event items of the forbidden reference set; unit tests with synthetic events that never pass through the shared capture point.
- **Excluded scope:** The static scanner and markers (ISSUE-009); the pytest plugin (ISSUE-010); the CI jobs (ISSUE-011).
- **Dependencies:** None
- **ADR constraints:** D3 (catalogue, isolation of planted events) and D4 (the catalogue is the single source).
- **Completion criteria:**
  - AC-08, AC-09, AC-11, and AC-24 pass with synthetic events.
  - Each event item of the forbidden reference set is a blocking finding. ISSUE-009 adds the two marker items.
  - In `test`, a synthetic third-party record at level `error` with text in `message` gets no LR-11c or LR-11d finding. The same record with a credential in `message` gets an LR-07 finding.
  - A missing or invalid required field is a report-only finding (LR-02 to LR-05).
  - A search of the report for each forbidden value of the event items finds nothing.
- **Verification evidence:**
  - **Focused tests:** Unit tests for each criterion.
  - **Regression tests:** The complete root pytest session passes.
  - **System validation:** From a clean checkout, run the evaluator on both reference sets and read the report.
  - **Security review:** Review the patterns, the finding classes, and the report for forbidden values.
  - **Rollback validation:** Revert the leaf on a local branch. The root pytest session passes.
  - **Operational validation:** The new tests run in the CI `test` job, and its public output contains no forbidden value.
  - **Documentation review:** Review the developer notes for the check.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `scripts/logging_check`, `pyproject.toml`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-008/delivery-receipt.md`
- **Planned labels:** type:feature, area:ci, risk:high, workflow:critical, impact:security, rdy-to-implement
- **Documentation impact:** Developer notes for the check, linked from the rules document (ISSUE-012).
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The reference sets contain synthetic values only. Public CI output must never show a forbidden value (QE-03).
- **Assumptions and accepted risks:** [ACCEPTED-RISK] The check cannot find every person name in free text or inspect untested code (SPEC-001).
- **Size-gate result:** `pass`

### ISSUE-009: [ci] Report forbidden log fields in source code

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The static scanner reports log calls with forbidden field names with file and line. A developer can mark one call as an exception for a report-only rule with a written reason. A marker for a blocking rule, or without a reason, is a blocking finding.
- **PRD requirements:** PR-05, PR-06, PR-07, PR-12, QE-01, QE-03
- **Specification acceptance criteria:** Primary: AC-07, AC-10, AC-21, AC-23, AC-26. Supporting: AC-22 (marker syntax; ISSUE-010 applies it to runtime events).
- **Included scope:** The two marker items of the forbidden reference set; the static scanner for the Python source of each ELIMS component; the `# logging-check: ignore[LR-xx] reason: <text>` syntax; the list of active exceptions in the output; tests on files in a temporary folder or in a pytest subprocess.
- **Excluded scope:** Scanning of TypeScript. The runtime match of a marker to events (ISSUE-010).
- **Dependencies:** ISSUE-008
- **ADR constraints:** D3 (static scanner) and D5 (markers apply only to report-only rules).
- **Completion criteria:**
  - AC-07, AC-10, AC-21, AC-23, and AC-26 pass.
  - 100% of the complete forbidden reference set, with the two marker items, is a blocking finding.
  - A search of the report for each forbidden value finds nothing.
  - A marker for LR-07 is a blocking finding, and the LR-07 finding stays.
  - The scanner reports 0 blocking findings for the ELIMS components.
- **Verification evidence:**
  - **Focused tests:** Tests for each criterion.
  - **Regression tests:** The complete root pytest session passes.
  - **System validation:** From a clean checkout, run the scanner on the complete repository. It reports 0 blocking findings.
  - **Security review:** Review that a marker cannot suppress a blocking rule, and that the report contains no forbidden value.
  - **Rollback validation:** Revert the leaf on a local branch. The root pytest session passes.
  - **Operational validation:** The new tests run in the CI `test` job, and its public output contains no forbidden value.
  - **Documentation review:** Review the marker syntax in the developer notes.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `scripts/logging_check`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-009/delivery-receipt.md`
- **Planned labels:** type:feature, area:ci, risk:high, workflow:critical, impact:security, rdy-to-implement
- **Documentation impact:** The marker syntax in the check notes.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** A marker cannot suppress a blocking rule.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`

### ISSUE-010: [ci] Check the log events of all Python tests

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** The root pytest session captures the log events of package, backend, and CLI tests with their log-call location, evaluates them at the end, and fails a test that breaks the capture.
- **PRD requirements:** PR-02, PR-03, PR-12, QE-01, QE-03
- **Specification acceptance criteria:** Primary: AC-03, AC-04, AC-05, AC-22. Supporting: AC-07, AC-24, AC-26 (end-to-end runs); AC-08, AC-09, AC-11 (end-to-end failure of the session); AC-21 (report of the runtime part).
- **Included scope:** The plugin that installs the host pipeline for the session; the single capture point in the host module of `elims-utils` (ADR-001 D3); capture integrity after each test; the list of test-only libraries with its two guard tests; the runtime match of markers; end-to-end tests in a pytester subprocess; a run of the existing `httpx2` query-string test of `backend/tests/test_security.py`. This leaf does not change that file, which ISSUE-002 owns.
- **Excluded scope:** The CI jobs (ISSUE-011).
- **Dependencies:** ISSUE-001, ISSUE-009
- **ADR constraints:** D3 (plugin, isolation, test-only libraries, capture integrity) and D5 (runtime match of markers).
- **Completion criteria:**
  - AC-03, AC-04, AC-05, and AC-22 pass.
  - In a pytest subprocess, a test that calls `fileConfig` fails by name, and a later forbidden package event is still reported.
  - The guard test fails for ELIMS code that calls `logging.getLogger("httpx2")`.
  - The guard tests fail for a listed library that is a runtime dependency or an ELIMS component.
  - The query-string test of `backend/tests/test_security.py` causes no finding.
  - The tests for the forbidden reference set pass while the root session reports no blocking finding from them.
  - In a pytest subprocess, a test that causes an event with a `password` field or a bearer-token value (AC-08), an email address or a client IP address (AC-09), or a full query string (AC-11) makes the session fail with the matching blocking finding and a non-zero exit status.
  - Each runtime finding names the component, the event, and the test, and the report contains no planted value.
  - The runtime part does not run in the CI jobs `packages` and `backend-mariadb`, and both jobs pass.
- **Verification evidence:**
  - **Focused tests:** Tests for each criterion, with pytest subprocesses. Each blocking rule family (LR-07, LR-08, LR-10) has one subprocess run that must end with a non-zero exit status.
  - **Regression tests:** The complete root pytest session passes. The CI jobs `packages` and `backend-mariadb` pass.
  - **System validation:** From a clean checkout, the root pytest session checks backend, package, and CLI events and reports 0 blocking findings.
  - **Security review:** Review the capture point, the list of test-only libraries, and the isolation of planted events.
  - **Rollback validation:** Revert the leaf on a local branch. The root pytest session passes without the plugin.
  - **Operational validation:** The CI `test` job shows the report of the check without forbidden values.
  - **Documentation review:** Review the developer notes for the check.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `scripts/logging_check`, `pyproject.toml`, `conftest.py`, `packages/elims-utils`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-010/delivery-receipt.md`
- **Planned labels:** type:feature, area:ci, area:utils, risk:high, workflow:critical, impact:security, rdy-to-implement
- **Documentation impact:** Developer notes for the check.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The capture point has no function to pause, filter, or bypass the capture.
- **Assumptions and accepted risks:** Threat T-08 of the CHANGE-001 threat model: a pull request can make the check weaker. The guard tests and the capture integrity of this leaf are controls.
- **Size-gate result:** `pass`

### ISSUE-011: [ci] Require the logging check before merge

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** A new `static-check` job runs on every pull request and joins the `needs` list of `ci-ok`. The runtime part runs in the existing `test` job. A blocking finding makes `ci-ok` fail. A revert of a leaf leaves CI working.
- **PRD requirements:** PR-12
- **Specification acceptance criteria:** Primary: AC-20, AC-31, AC-33. Supporting: AC-01 (a change of the rules document runs the job).
- **Included scope:** The `static-check` job without a path filter, with the scanner, the consistency test, and the guard tests; the `ci-ok` change; the evidence of the two test pull requests (see the assumptions of this leaf).
- **Excluded scope:** Changing the `main` ruleset and creating the `RELEASE_PLEASE_TOKEN` secret (owner steps).
- **Dependencies:** ISSUE-010, ISSUE-012
- **ADR constraints:** D3 (static job) and D6 (merge gate through `ci-ok`). Agents must not change the ruleset.
- **Completion criteria:**
  - AC-31 passes: `ci-ok` reports a result on the pull request that reverts the change of ISSUE-011, and the backend handles requests with and without the header.
  - AC-33 passes: a read-only `gh api` query shows `ci-ok` in the required status checks of the `main` ruleset.
  - AC-20 passes: on the pull request with the planted finding, the logging check and `ci-ok` fail, and GitHub shows the merge as blocked.
  - A test in the `static-check` job reads `.github/workflows/ci.yml`. It fails when the workflow has a path filter, when the `static-check` job has a path filter or a condition, when `ci-ok` does not need the job, or when the job does not run the scanner, the consistency test, and the guard tests. A pull request that changes only the logging rules document therefore runs the job (ADR-001, Verification).
- **Verification evidence:**
  - **Focused tests:** The commands of the `static-check` job pass on the candidate and fail on a planted finding. actionlint passes.
  - **Regression tests:** All CI jobs pass on the candidate pull request.
  - **System validation:** The journey of a contributor: a blocking finding stops the pull request, and its correction makes `ci-ok` pass.
  - **Security review:** Review the workflow permissions and that no path filter can skip the job.
  - **Rollback validation:** AC-31 on the revert pull request.
  - **Operational validation:** AC-20 and AC-33.
  - **Documentation review:** Review `docs/operations/workflow-reference.md`.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:high`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `.github/workflows/ci.yml`, `docs/operations/workflow-reference.md`, `github:main-ruleset`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile). The owner must also authorize the two test pull requests (see the assumptions of this leaf).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-011/delivery-receipt.md`
- **Planned labels:** type:feature, area:ci, risk:high, workflow:critical, impact:operations, rdy-to-implement
- **Documentation impact:** Update `docs/operations/workflow-reference.md` for the new job.
- **Migration and rollout impact:** A new CI job. A revert removes the job and its `ci-ok` entry together.
- **Security and privacy impact:** Threats T-08 and T-09 of the CHANGE-001 threat model.
- **Assumptions and accepted risks:** **Test pull requests.** AC-20 and AC-31 need two pull requests from the candidate commit:
  - Pull request 1 adds a log call with a forbidden field name and a synthetic value (AC-20).
  - Pull request 2 reverts the change of ISSUE-011. It removes the `static-check` job and its `ci-ok` entry (AC-31).
  - The delivery runner must not open them. The owner opens them, or explicitly authorizes an interactive agent session to open them.
  - Nobody merges them. They are closed after the evidence is recorded.
  - Without this evidence, Chapter 6 stops. The owner restarts the delivery when the evidence is available.
- **Size-gate result:** `pass`

### ISSUE-012: [docs] Publish the logging rules document

- **Type:** `leaf`
- **Parent:** ISSUE-000
- **Outcome:** One logging rules document states all rules, each with an identifier and an example, in STE-assisted language. A test fails when a catalogue rule is missing from it.
- **PRD requirements:** PR-01, PR-03, PR-04, QE-06, QE-07
- **Specification acceptance criteria:** Primary: AC-01, AC-02, AC-06. Supporting: None.
- **Included scope:** The rules document; the link from the documentation index; examples for each rule; the consistency test between the catalogue and the document; a strict MkDocs build.
- **Excluded scope:** Changes to the rules.
- **Dependencies:** ISSUE-010
- **ADR constraints:** D4. The document is hand-written, and the catalogue is the single source of rule identifiers.
- **Completion criteria:**
  - AC-01, AC-02, and AC-06 pass.
  - LR-06 is a `should` rule, and the check does not report it.
- **Verification evidence:**
  - **Focused tests:** The consistency test passes, and it fails when a rule is removed from a copy of the document.
  - **Regression tests:** The complete root pytest session passes. The strict MkDocs build passes.
  - **System validation:** In the built site, a reader goes from the documentation index to the rules document and finds each rule with an example.
  - **Security review:** Review that the examples contain synthetic values only.
  - **Rollback validation:** Revert the leaf on a local branch. The strict MkDocs build and the root pytest session pass.
  - **Operational validation:** The CI `docs` job builds the document.
  - **Documentation review:** Review AC-01, AC-02, and AC-06.
  - **Human acceptance:** The owner supplies a receipt for the exact candidate commit.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, privacy, production, public-behavior, security
- **Risk:** `risk:medium`
- **Evidence contract:** all items in the verification evidence are required. They are the minimum contract of the `critical` profile.
- **Exclusive resources or boundaries:** `docs/contributing`, `docs/index.md`, `mkdocs.yml`, `scripts/logging_check`
- **Retry budget:** 3
- **Human gate:** Human acceptance (critical profile).
- **Evidence receipt:** `artifacts/afk-delivery/ISSUE-012/delivery-receipt.md`
- **Planned labels:** type:documentation, area:documentation, area:ci, risk:medium, workflow:critical, impact:documentation, rdy-to-implement
- **Documentation impact:** This leaf is the documentation.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** [ACCEPTED-RISK] No regulatory frame applies to logging now (SPEC-001). The rules document makes no claim of conformance.
- **Size-gate result:** `pass`

## Uncovered or duplicate scope

- **Uncovered criteria:** none.
- **Duplicates:** none. Each criterion has one primary leaf.
- **Out of the plan:** frontend log events and readable development output. Sibling PRDs cover them.

## Open planning questions

None. On 2026-12-07, the owner confirmed:

1. 12 leaves, with the pytest plugin as a separate leaf.
2. The owner steps stay as a checklist in the main issue.
3. Leaves that share files run in separate waves.
4. The test-only CLI command is in ISSUE-004.
5. After the first issue review (R7): the header rename is released in a minor version, as an exception to the title rule for breaking changes.
6. After the first issue review (R8): the owner steps are complete before publication. Two test pull requests for ISSUE-011 need explicit authorization and are never merged.
7. After the first issue review (R9): the failure output is verified in the built backend image.
8. After the first issue review (R1): ISSUE-001 removes `fileConfig`.
9. After the second issue review (R6), on 2026-12-09: the standard output of
   `alembic ... --sql` can contain log events. The owner accepts this. No repository
   document or workflow uses `--sql`.
10. After the second issue review (R5), on 2026-12-09: a test of the workflow file replaces
    a third test pull request for the documentation-only trigger.
11. After the second issue review (R5), on 2026-12-09: the revert pull request of AC-31
    reverts the change of ISSUE-011.

## Agent decisions

[AGENT-DECISION] D-1: Which leaf changes the host module of `elims-utils` for the capture point (third issue review, R-1)

- Options: ISSUE-001 builds the capture point; ISSUE-010 builds it and ISSUE-005 waits for ISSUE-010.
- Choice: ISSUE-010 builds it, and ISSUE-005 depends on ISSUE-010.
- Reason: the issue reviewer recommends it, and the runtime check is then active when ISSUE-005, ISSUE-006, and ISSUE-007 add their failure tests.
- Reversal: change one dependency and one resource entry before publication.

[AGENT-DECISION] D-2: Does ISSUE-010 change `backend/tests/test_security.py` (third issue review)

- Options: ISSUE-010 changes the file; ISSUE-010 only runs the existing test.
- Choice: ISSUE-010 only runs the existing test.
- Reason: the query-string test already exists. ISSUE-001 updates it for the new pipeline, and ISSUE-002 updates it for the rename. ISSUE-002 depends on ISSUE-001.
- Reversal: add the file to the resources of ISSUE-010 and a dependency on ISSUE-002.

## Review rounds

| Round | Issue review | Required findings | Correction |
| --- | --- | --- | --- |
| 1 | First review | R1 to R10 | Revision of 2026-12-07 |
| 2 | Second review | R1, R2, R3, R5, R6 | Revision of 2026-12-09 |
| 3 | Third review | R-1 (capture point) | D-1 and D-2 |
| 4 | Fourth review, two runs | R-1 (runtime failure exit), R-1 (query-string test) | This revision |

The review-convergence rule permits at most five correction rounds without a human.

## Assumption and risk ownership

| Item | State | Owning leaf | Verification, mitigation, or reassessment | Required gate |
| --- | --- | --- | --- | --- |
| The failure output is the same on the Python version of the production image (3.15) as in CI (3.13). Owner: Fabien Meyer. If false, a failed production start can write an exception message or plain text. | [UNVERIFIED] | ISSUE-005 | Run the startup-failure case of AC-35 and the cases of AC-38 in the built backend image. | Chapter 6 of ISSUE-005 |
| ELIMS does not need to follow a regulatory frame for logging now (SPEC-001). | [ACCEPTED-RISK] | ISSUE-012 | The rules document makes no claim of conformance. Reassess on the conditions in SPEC-001. | Documentation review |
| The check cannot find every person name or inspect untested code (SPEC-001, threat T-07). | [ACCEPTED-RISK] | ISSUE-008 | Reference sets, code review, and security review. Reassess when forbidden data is found in a log event. | Security review |
| A running process can write plain text outside the pipeline (threat T-04). | [ACCEPTED-RISK] | ISSUE-006 | The production sample of AC-18 detects it. Reassess on the conditions in the threat model. | Security review |
| A pull request can make the check weaker (threat T-08, medium). | Remaining risk in the threat model | ISSUE-010 | Guard tests, capture integrity, and code review. | Security review |
| A flood of requests can delete earlier log events (threat T-11, medium). | Remaining risk in the threat model | ISSUE-002 | An invalid header adds at most one event (AC-16). Reassess before production business routes open. | Security review |
| The standard output of `alembic ... --sql` contains log events. Accepted by Fabien Meyer on 2026-12-09. | [ACCEPTED-RISK] | ISSUE-001 | The command reference states it. Reassess when a workflow needs SQL scripts from Alembic. | Documentation review |
| A failed check does not block a merge until `ci-ok` is required (threat T-09). | Open owner step | ISSUE-011 | The owner completes the steps before publication. The leaf verifies AC-33. | Chapter 6 of ISSUE-011 |
| Only `backend/tests/test_security.py` consumes `X-Request-ID` and `request_id`. `backend/app/logging.py` produces them. | Verified | ISSUE-002 | Run `git grep` again when the leaf starts. | Code review |

## Approval

The frontmatter records the approval state. The owner approves this plan with `/approve`
after the independent issue review returns `pass`. The approval authorizes the reviewed
plan and every label wave. The owner completes the owner steps of the main issue before
publication.

## GitHub publication

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-000 | pending | pending | None | type:tracking, area:repository | pending |
| ISSUE-001 | pending | pending | ISSUE-000 | type:feature, area:backend, area:utils, risk:high, workflow:critical, impact:operations, impact:privacy, rdy-to-implement | pending |
| ISSUE-002 | pending | pending | ISSUE-000 | type:feature, area:backend, risk:high, workflow:critical, impact:breaking, impact:privacy, rdy-to-implement | pending |
| ISSUE-003 | pending | pending | ISSUE-000 | type:feature, area:frontend, risk:medium, workflow:critical, rdy-to-implement | pending |
| ISSUE-004 | pending | pending | ISSUE-000 | type:feature, area:cli, risk:high, workflow:critical, rdy-to-implement | pending |
| ISSUE-005 | pending | pending | ISSUE-000 | type:feature, area:backend, area:utils, area:infrastructure, risk:high, workflow:critical, impact:operations, rdy-to-implement | pending |
| ISSUE-006 | pending | pending | ISSUE-000 | type:feature, area:backend, area:infrastructure, risk:high, workflow:critical, impact:operations, rdy-to-implement | pending |
| ISSUE-007 | pending | pending | ISSUE-000 | type:feature, area:cli, risk:high, workflow:critical, rdy-to-implement | pending |
| ISSUE-008 | pending | pending | ISSUE-000 | type:feature, area:ci, risk:high, workflow:critical, impact:security, rdy-to-implement | pending |
| ISSUE-009 | pending | pending | ISSUE-000 | type:feature, area:ci, risk:high, workflow:critical, impact:security, rdy-to-implement | pending |
| ISSUE-010 | pending | pending | ISSUE-000 | type:feature, area:ci, area:utils, risk:high, workflow:critical, impact:security, rdy-to-implement | pending |
| ISSUE-011 | pending | pending | ISSUE-000 | type:feature, area:ci, risk:high, workflow:critical, impact:operations, rdy-to-implement | pending |
| ISSUE-012 | pending | pending | ISSUE-000 | type:documentation, area:documentation, area:ci, risk:medium, workflow:critical, impact:documentation, rdy-to-implement | pending |

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 22
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 65626
  estimated-output-tokens: 16407
  exact-context-used: unavailable
```
