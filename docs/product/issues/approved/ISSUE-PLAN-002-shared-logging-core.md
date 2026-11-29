---
id: ISSUE-PLAN-002
title: Shared logging API and event pipeline in elims-utils
status: approved
owner: Fabien Meyer
created: 2026-11-29
updated: 2026-11-29
approved_by: Fabien Meyer
approved_at: 2026-11-29
related_prd: PRD-002
related_specifications: [SPEC-003]
related_decisions: [ADR-005]
product_review: pass
issue_review: pass
github_repository: FabienMeyer/elims
github_publication: published
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
planned_labels: [type:tracking, type:feature, type:maintenance, type:documentation, area:utils, area:repository, area:documentation, risk:low, risk:medium, risk:high, impact:documentation, impact:operations, impact:privacy, rdy-to-implement]
---

## Delivery outcome

Developers of the backend, the domain packages, and `elims-cli` can write log events through one `elims-utils` API. The capability uses one pipeline for each process, one event shape, scoped context, a bridge for the root logger of the standard logging module, and standard output as its only output. A failed or blocked output never stops, fails, or delays the code that writes an event. The underlying logging library stays hidden, and an automatic check keeps it hidden.

This plan covers PRD-002 (outcome A1) and SPEC-003 version 3 only. The sibling outcomes A2, B, C, D, and E are outside it. No consumer adopts the capability in this plan (SPEC-003 AD01).

**Delivery decisions of the owner, 2026-11-29.**

- The work is one tracking issue and 9 leaf issues, in the shape of the hierarchy below. The owner split the first leaf into a dependency leaf and an events leaf after the second issue review, to meet the leaf size gate.
- Each leaf documents its own behavior. ISSUE-010 reviews the completeness of the documentation and verifies the release.
- The Release Please pull request must not be merged until ISSUE-010 is closed. This keeps an incomplete capability out of a published release.

**Constraints for every leaf.**

- A leaf may change only the paths in SPEC-003 AD02 and none of the paths in AD03. In particular, it must not change `backend/`, another package, `.github/workflows/`, `CHANGELOG.md`, the release files, or a version field.
- A leaf that adds public API uses the commit type `feat` and the scope `utils`. The dependency leaf (ISSUE-002) adds no public API and uses the commit type `build`. Release Please calculates the minor version (SPEC-003 K03b). A leaf never sets a version.
- `uv.lock` is regenerated with uv 0.13.7. An older uv rewrites the whole file (SPEC-003 "Compatibility").
- Each leaf passes the checks of `CLAUDE.md`: ruff check, ruff format check, mypy with strict mode, and `pytest --cov` with at least 80% coverage. The commands of `docs/operations/command-reference.md` and GitHub Actions are the authority.
- Each leaf documents the behavior it adds in the documentation of `elims-utils`, and its tests name their acceptance criterion and PRD requirement.
- A leaf that adds a documentation page adds its own `elims-utils` navigation entry in the root `mkdocs.yml` (SPEC-003 AD02), so that the strict MkDocs build passes in its pull request.
- A test never commits a file outside `packages/elims-utils/` and never changes `backend/` or another package (SPEC-003 AD03). A test that needs such a file creates it in a temporary directory.

## Main tracking issue

### Title

`[tracking] Ship the shared logging API and event pipeline in elims-utils`

### Body

**Outcome.** `elims-utils` supplies one logging API with one pipeline, one event shape, scoped context, a standard-logging bridge for the root logger, and a non-blocking standard output that survives failures.

**Source documents.**

- PRD: `docs/product/requirements/draft/PRD-002-shared-logging-wrapper.md`
- Specification: `docs/specifications/approved/SPEC-003-shared-logging-core.md` (version 3)
- Architecture result: `docs/decisions/assessments/SPEC-003-assessment.md` (version 3), which adopts ADR-005 decisions 1 to 4 and 6

**Children.** ISSUE-002 to ISSUE-010 (checklist). This issue closes when all children close.

**Release constraint.** Do not merge the Release Please pull request until ISSUE-010 is closed.

**Out of scope.** Protection of sensitive data (sibling B), settings and terminal output (sibling A2), backend adoption (sibling C), log files (sibling D), Grafana (sibling E). No consumer adopts the capability (SPEC-003 AD01).

**Labels.** `type:tracking`, `area:utils`. This issue never receives `rdy-to-implement`.

## Issue hierarchy

```text
ISSUE-001 [tracking] Ship the shared logging API and event pipeline in elims-utils
|-- ISSUE-002 [utils] Add the logging library dependency without breaking consumers
|-- ISSUE-003 [utils] Write structured events to standard output
|-- ISSUE-004 [utils] Bridge standard logging through the pipeline
|-- ISSUE-005 [utils] Carry scoped context across tasks and loggers
|-- ISSUE-006 [utils] Write exceptions as error type and frames only
|-- ISSUE-007 [utils] Keep event writing independent of output speed
|-- ISSUE-008 [utils] Report output failures once and keep working
|-- ISSUE-009 [repository] Fail the build on direct library imports
`-- ISSUE-010 [utils] Document the logging capability for the release
```

The hierarchy has one level below the main issue. No child tracking issue is necessary.

## Acceptance-criteria traceability

| Acceptance criterion | Primary leaf issue | Supporting issues | Coverage |
| --- | --- | --- | --- |
| AC01 | ISSUE-003 | None | Covered |
| AC02 | ISSUE-002 | ISSUE-010 (release check) | Covered |
| AC03 | ISSUE-005 | ISSUE-003, ISSUE-004 | Covered |
| AC04 | ISSUE-004 | None | Covered |
| AC05 | ISSUE-004 | None | Covered |
| AC06 | ISSUE-004 | None | Covered |
| AC07 | ISSUE-003 | None | Covered |
| AC08 | ISSUE-004 | None | Covered |
| AC09 | ISSUE-003 | ISSUE-004, ISSUE-005, ISSUE-006 | Covered |
| AC10 | ISSUE-005 | ISSUE-003 | Covered |
| AC11 | ISSUE-003 | None | Covered |
| AC12 | ISSUE-006 | ISSUE-004 | Covered |
| AC13 | ISSUE-005 | ISSUE-004 | Covered |
| AC14 | ISSUE-005 | None | Covered |
| AC15 | ISSUE-005 | None | Covered |
| AC16 | ISSUE-005 | ISSUE-004 | Covered |
| AC17 | ISSUE-008 | ISSUE-007 | Covered |
| AC18 | ISSUE-007 | None | Covered |
| AC19 | ISSUE-008 | None | Covered |
| AC20 | ISSUE-008 | ISSUE-007 | Covered |
| AC21 | ISSUE-007 | None | Covered |
| AC22 | ISSUE-007 | None | Covered |
| AC23 | ISSUE-002 | None | Covered |
| AC24 | ISSUE-010 | ISSUE-003 | Covered. Verified on the Release Please pull request after the leaves merge. |
| AC25 | ISSUE-009 | None | Covered |
| AC26 | ISSUE-010 | All leaves | Covered |
| AC27 | ISSUE-010 | All leaves | Covered |
| AC28 | ISSUE-002 | All leaves | Covered |
| AC29 | ISSUE-010 | All leaves | Covered |
| AC30 | ISSUE-004 | None | Covered |
| AC31 | ISSUE-004 | None | Covered |
| AC32 | ISSUE-003 | None | Covered |
| AC33 | ISSUE-004 | None | Covered |
| AC34 | ISSUE-004 | None | Covered |
| AC35 | ISSUE-008 | None | Covered |
| AC36 | ISSUE-003 | None | Covered |

All 36 acceptance criteria have exactly one primary leaf. ISSUE-002: 3. ISSUE-003: 6. ISSUE-004: 8. ISSUE-005: 6. ISSUE-006: 1. ISSUE-007: 3. ISSUE-008: 4. ISSUE-009: 1. ISSUE-010: 4.

PRD quality expectations map to leaves as follows: Q01 to ISSUE-010 (AC26), Q02 to ISSUE-009 (AC25), Q03 to ISSUE-005 (AC16), Q04 to ISSUE-007 and ISSUE-008 (AC17 to AC22, AC35), Q05 to ISSUE-010 (AC27), Q06 to ISSUE-002 (AC28).

## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-002 | None | It adds the dependency and the lock entry, and proves that the packages still work. |
| ISSUE-009 | None | The check bans imports. It needs no pipeline code. |
| ISSUE-003 | ISSUE-002 | The pipeline and the public API use the library that ISSUE-002 adds. |
| ISSUE-004 | ISSUE-003 | The bridge writes through the pipeline that ISSUE-003 adds. |
| ISSUE-005 | ISSUE-003, ISSUE-004 | AC03 and AC13 write standard logging events inside a scope. |
| ISSUE-006 | ISSUE-003, ISSUE-004 | It adds exception content to the event shape, also for events that come through the bridge (E10). |
| ISSUE-007 | ISSUE-003 | It replaces the direct write of ISSUE-003 with a queue. |
| ISSUE-008 | ISSUE-007 | The failure report and the second test output need the output writer of ISSUE-007. |
| ISSUE-010 | ISSUE-002 to ISSUE-009 | It checks the whole change set, the documentation, and the release. |

The order has no cycle. ISSUE-002 and ISSUE-009 can start at once. ISSUE-004 and ISSUE-007 can run in parallel after ISSUE-003. ISSUE-005 and ISSUE-006 follow ISSUE-004. ISSUE-008 follows ISSUE-007.

## Issue drafts

### ISSUE-001: Ship the shared logging API and event pipeline in elims-utils

- **Type:** `tracking`
- **Parent:** None
- **Outcome:** The tracking issue of the delivery outcome in "Main tracking issue".
- **PRD requirements:** PRD-002-R01 to R12 through its children.
- **Specification acceptance criteria:** AC01 to AC36 through its children.
- **Included scope:** None. It holds no implementation work.
- **Excluded scope:** All implementation.
- **Dependencies:** ISSUE-002 to ISSUE-010.
- **ADR constraints:** None.
- **Completion criteria:** All children are closed.
- **Verification evidence:** The closed state of the children.
- **Planned labels:** `type:tracking`, `area:utils`.
- **Documentation impact:** None.
- **Migration and rollout impact:** The Release Please pull request must not be merged until ISSUE-010 is closed.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** None. The accepted risk is owned by ISSUE-010.
- **Size-gate result:** `pass` (a tracking issue has no size gate).

### ISSUE-002: Add the logging library dependency without breaking consumers

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** `elims-utils` declares the underlying logging library as a required dependency, and the packages that use `elims-utils` still install, build, and work.
- **PRD requirements:** PRD-002-R12 (compatibility part). It prepares R01 and R02.
- **Specification acceptance criteria:** AC02, AC23, AC28.
- **Included scope:**
  - The required dependency on the underlying library with the range `>=25.5,<27`, in `packages/elims-utils/pyproject.toml`.
  - The `elims-utils` entry of `uv.lock`, generated with uv 0.13.7.
  - An entry under "Unreleased" in `packages/elims-utils/docs/changelog.md` that states the new required dependency.
  - The commit type `build` with the scope `utils`. The branch type is `chore`, because `build` is not an allowed branch type (`docs/contributing/issues-and-branches.md`).
- **Excluded scope:** Any public API, start step, pipeline, or event shape (ISSUE-003). Any import of the library in the source of `elims-utils`: no code uses the library in this leaf. Any change of `backend/` or another package, including the dependency of the backend on the library (sibling C).
- **Dependencies:** None.
- **ADR constraints:** ADR-005 decision 2 (required dependency, `>=25.5,<27`; the part about the backend does not apply) and decision 1 (the library stays behind the public API). The assessment adopts these decisions for SPEC-003.
- **Completion criteria:**
  - `scripts/check_wheels.py` installs the built wheels together and passes (AC02).
  - The existing tests of `utc_now` pass, and `utc_now` imports from `elims_utils` as before (AC23).
  - The build, the tests, and the strict type checks of `elims-utils` pass when the package is built alone (AC28).
  - `uv sync --locked` passes, the diff of `uv.lock` is only the `elims-utils` entry, and no package is added.
  - The lowest-direct-versions CI job resolves the lower bound `25.5` and passes.
  - The changelog has the "Unreleased" entry for the dependency.
- **Verification evidence:** The CI jobs that run `scripts/check_wheels.py`, the strict type check, the package tests, and the lowest-direct-versions resolution. The diff of `uv.lock`. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:maintenance`, `area:utils`, `risk:high`, `rdy-to-implement`. No `impact:*` label applies, because the leaf adds no behavior.
- **Documentation impact:** The changelog entry.
- **Migration and rollout impact:** Every package that uses `elims-utils` receives the new required dependency, for example `elims-com`, although no code uses it yet. The leaf is reverted by removing the dependency and the lock change. The release waits for ISSUE-010.
- **Security and privacy impact:** A new third-party runtime dependency. `uv.lock` pins it, and the dependency checks of CI apply to it.
- **Assumptions and accepted risks:** The verified item that the lock changes only in the `elims-utils` entry (SPEC-003) is checked again by the diff of `uv.lock`.
- **Size-gate result:** `pass`. One outcome: the dependency is in place and nothing breaks. It has 3 criteria and can be reverted alone. A pull request title for this leaf uses the type `build` and the scope `utils`.

### ISSUE-003: Write structured events to standard output

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** An application starts one pipeline, and ELIMS code writes events in one shape to standard output through a public API of `elims_utils`, with no import of the underlying library by the consumer.
- **PRD requirements:** PRD-002-R01, R02, R06, R07. It supports R03.
- **Specification acceptance criteria:** AC01, AC07, AC09, AC11, AC32, AC36.
- **Included scope:**
  - The public API exported from `elims_utils`: the start step and the event writing calls.
  - The pipeline with standard output as the only output, the fixed minimum level `info`, and the start step with no setting (ST01, ST07, L01, L02, O01).
  - The event shape (E01 to E09), `component` for code of ELIMS packages (E05), and UTF-8 output whatever the encoding of the stream (E01).
  - An entry under "Unreleased" in `packages/elims-utils/docs/changelog.md` for the capability.
  - Documentation of the event shape (E11) and of use, the start step, and the fixed level and output.
  - The documentation statement that only an application calls the start step, and a package never does (ST04).
  - The commit type `feat` with the scope `utils`.
- **Excluded scope:** The dependency and the lock entry (ISSUE-002). The standard logging bridge (ISSUE-004). A second start step (ST06): ISSUE-004 owns it for all events. The behavior of an ELIMS event before the start step (ST03, ISSUE-004): the tests of this leaf do not assume it. Context scopes (ISSUE-005). Exceptions (ISSUE-006). The queue and the failure behavior (ISSUE-007, ISSUE-008). The repository check (ISSUE-009). Any change of `backend/` or another package.
- **Dependencies:** ISSUE-002.
- **ADR constraints:** ADR-005 decision 1 (the library is hidden behind the public API). Decision 4 (no global state of the library, own logger). Decision 7 (component from the import name; the backend mapping does not apply). The assessment adopts these decisions for SPEC-003.
- **Completion criteria:**
  - A test package that imports only `elims_utils` writes an event, and standard output has one JSON line with the keys of E02 to E06 (AC01, AC07, AC09).
  - Standard error has no event (AC07).
  - After the start step and one event, the global configuration of the underlying library is unset: `structlog.is_configured()` is false (ADR-005 decision 4; a test in `packages/elims-utils/tests/` names ADR-005 decision 4).
  - A named field with a reserved name is written as `field_<name>` (E07; a test names E07). The case with a context field is part of AC10 and belongs to ISSUE-005.
  - A value that is not a JSON type is written as its text form, and a value without a text form is `<unrepresentable>` (AC11).
  - The event is valid UTF-8 when the stream encoding is `cp1252` (AC36).
  - An `info` event of a package is written, and a `debug` event of a package gives no output (L02).
  - The start step has no parameter for the level or the output (ST07).
  - `elims_utils` imports, starts, and writes an event in an environment with no web framework, and the package metadata lists none (AC32).
- **Verification evidence:** Unit tests that name AC01, AC07, AC09, AC11, AC32, and AC36, and tests for L02, ST07, E07, and ADR-005 decision 4 that name their rule or decision. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:high`, `impact:privacy`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-002. It is added when those issues close (see "Label waves").
- **Documentation impact:** The documentation of `elims-utils` (usage, API, event shape) and the changelog.
- **Migration and rollout impact:** No consumer adopts the capability (AD01). The release waits for ISSUE-010. Until ISSUE-007 and ISSUE-008 merge, ISSUE-003 and ISSUE-004 write directly to the output. In this state a failed write can reach the caller. A blocked output can also hold the caller (F01, F03). The release hold covers this interim state.
- **Security and privacy impact:** The pipeline does not protect sensitive data until sibling B. The documentation must state this limit (SPEC-003 "Security and privacy"). Consumers must not adopt the capability before sibling B is approved.
- **Assumptions and accepted risks:** The verified item about `cp1252` redirected output (SPEC-003) is checked again by AC36.
- **Size-gate result:** `pass`. One outcome: events in the output. It has 6 criteria that share one mechanism.

### ISSUE-004: Bridge standard logging through the pipeline

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** Records that reach the root logger of the standard logging module appear once in the pipeline output after the start step, and the capability changes nothing in the standard logging module before the start step or at import.
- **PRD requirements:** PRD-002-R03, R04, R05.
- **Specification acceptance criteria:** AC04, AC05, AC06, AC08, AC30, AC31, AC33, AC34.
- **Included scope:**
  - Events of ELIMS packages before the start step go to the standard logging module with the logger name equal to the component (ST03).
  - No change of the standard logging module at import (ST02).
  - The start step replaces the handlers of the root logger with the pipeline and sets the root level to `info`, and changes no other logger (ST08).
  - Loggers that do not propagate stay outside the pipeline (ST09).
  - Standard level numbers map to the levels of L01 (L03). The component of a standard logging event is the first part of the logger name, or `root` (E05).
  - A second start step does not start a second pipeline and does not duplicate an event (ST06). This leaf owns ST06 for events of packages and for records of the standard logging module.
  - Documentation of the bridge, its limits (ST09), what the start step changes (ST08), and how a package avoids a change of the application configuration (ST02, ST03, K06).
- **Excluded scope:** The handlers of Uvicorn, Alembic, and every other logger (sibling C). Context scopes (ISSUE-005). Any change of `backend/`.
- **Dependencies:** ISSUE-003.
- **ADR constraints:** ADR-005 decision 3 for the root logger only, and decision 4 (no change before the start step). The takeover of other loggers does not apply (SPEC-003 assessment, AQ3).
- **Completion criteria:**
  - A host root handler and level stay unchanged by the import and by an ELIMS package that writes before the start step (AC04, AC31).
  - After the start step, a record of a foreign logger appears once with the right component, message, level, and extra field (AC05, AC06, AC30).
  - The root logger has the pipeline as its only handler and the level `info`, and no other logger changes (AC33).
  - A logger that does not propagate gives no pipeline event, and a logger with its own handler that propagates gives one pipeline event (AC34).
  - A second start step does not duplicate an event (AC08).
- **Verification evidence:** Unit tests that name AC04, AC05, AC06, AC08, AC30, AC31, AC33, and AC34, which restore the standard logging module after each test. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:high`, `impact:operations`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-003. It is added when those issues close (see "Label waves").
- **Documentation impact:** The documentation of the bridge and its limits, and of how a package avoids a change of the application configuration (K06). Also the rule that an application loses its own root handlers at the start step.
- **Migration and rollout impact:** An application that has its own handlers on the root logger loses them at the start step (ST08). No consumer adopts the capability yet.
- **Security and privacy impact:** Third-party records, with their messages and extra fields, reach the output as written until sibling B (SPEC-003 residual risk). The documentation states it.
- **Assumptions and accepted risks:** The verified item about the root level, propagation, and the Uvicorn defaults (SPEC-003) is checked again by AC33 and AC34 on each run.
- **Size-gate result:** `pass`. One outcome: the root-logger bridge. It maps to 8 criteria that share one mechanism and one ownership boundary.

### ISSUE-005: Carry scoped context across tasks and loggers

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** A caller attaches context fields to a scope, and every event of the scope carries them, from ELIMS code and from the standard logging module, without leaks between scopes that run at the same time.
- **PRD requirements:** PRD-002-R08, R09. Also Q03.
- **Specification acceptance criteria:** AC03, AC10, AC13, AC14, AC15, AC16.
- **Included scope:**
  - Open and close a scope with context fields (X01), nested scopes (X02), and no fields after the scope ends (X03).
  - The rules for a context field that has a reserved name or the same name as a named field: the key is `field_<name>` (E07), and the named field wins (E08).
  - Propagation to the task of `asyncio.create_task` and to work of `asyncio.to_thread`, and not to `threading.Thread` or `loop.run_in_executor` (X04).
  - Isolation between concurrent tasks and threads (X05).
  - Documentation of scopes and the propagation rules (K06).
- **Excluded scope:** Context for the worker threads of a web framework (sibling C). Protection of context values (sibling B).
- **Dependencies:** ISSUE-003, ISSUE-004.
- **ADR constraints:** ADR-005 decision 4 (own context variable, no global state). Decision 5 in part: the caller thread merges the context before the event enters a queue.
- **Completion criteria:**
  - A scope field and a named field with the same name give the named field, and a context field with a reserved name is written as `field_<name>` (AC10).
  - The three events of AC13 carry the context field, and the event after the scope does not.
  - Nested scopes give the fields of AC14.
  - The four ways to start work give the results of AC15 on Python 3.13 and in the Python 3.14 CI job.
  - 50 tasks and 20 threads with their own scopes leak no field (AC16).
  - One package event, one standard logging event, and one event in a scope share one output (AC03).
- **Verification evidence:** Unit tests that name AC03, AC10, AC13, AC14, AC15, and AC16. The Python 3.14 CI job. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:medium`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-003 and ISSUE-004. It is added when those issues close (see "Label waves").
- **Documentation impact:** Scopes, propagation rules, and the limits for threads.
- **Migration and rollout impact:** None. No consumer adopts the capability yet.
- **Security and privacy impact:** Context fields are not protected until sibling B. The documentation states it.
- **Assumptions and accepted risks:** The verified item about thread context (SPEC-003, three interpreters) is checked again by AC15 on each run.
- **Size-gate result:** `pass`. It has 6 criteria that share one mechanism: the scope.

### ISSUE-006: Write exceptions as error type and frames only

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** An event with an exception shows the class and the frames, and never the exception message, the source lines, or the local values.
- **PRD requirements:** PRD-002-R07 (event shape).
- **Specification acceptance criteria:** AC12.
- **Included scope:** `error_type`, and the `traceback` array with `type` and `frames` (`file`, `line`, `function`) for each exception in the chain (E10). This applies to events of ELIMS code and to records of the standard logging module that carry `exc_info`. The public way to attach an exception to an event (SPEC-003 "Inputs"): the event writing calls of ISSUE-003 have no parameter for it. The name is decided at implementation. The documentation of the exception keys.
- **Excluded scope:** Protection of other sensitive data (sibling B). The handling of an exception that no code handles (F08, sibling C).
- **Dependencies:** ISSUE-003, ISSUE-004 (the bridge carries the records with `exc_info`).
- **ADR constraints:** ADR-005 decision 3 for the root logger. The key names are in SPEC-003 OQ2.
- **Completion criteria:**
  - An `error` event with a chain of two exceptions and the message `tok-123456` has `error_type` and a `traceback` with two items with frames only, and no output contains the message text or a source line (AC12).
  - A standard logging record with `exc_info`, written after the start step, gives `error_type` and `traceback` with frames only, and no output contains the exception message, a source line, or a local value (E10; a test names E10).
- **Verification evidence:** A unit test that names AC12, and a unit test that names E10 for the standard logging record. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:medium`, `impact:privacy`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-003 and ISSUE-004. It is added when those issues close (see "Label waves").
- **Documentation impact:** The exception keys in the event shape documentation (E11), and the name and use of the public call that attaches an exception.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The exception message and the local values never reach the output. The traceback shows file names, line numbers, and function names, which can show the layout of the code (SPEC-003 "Security and privacy").
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`.

### ISSUE-007: Keep event writing independent of output speed

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** Code that writes an event never waits for the output, a full queue drops new events with one report, and a normal process exit writes the queued events within 5 seconds.
- **PRD requirements:** PRD-002-R10 (delay and queue part). Also Q04.
- **Specification acceptance criteria:** AC18, AC21, AC22.
- **Included scope:**
  - The limited queue and its documented size of 1000 events (O02).
  - The drop of the new event when the queue is full, and the report in the form of F04 once for each run of the process (F03, F04).
  - The write of the queued events at normal exit, with a wait of at most 5 seconds (O03).
  - Nothing on standard output other than events, and nothing on standard error other than the reports of F01 and F04 (O04).
  - Documentation of the queue size, the drop behavior, and the exit wait.
- **Excluded scope:** The failure report of F01 and the second test output (ISSUE-008). A setting for the queue size (sibling A2).
- **Dependencies:** ISSUE-003.
- **ADR constraints:** ADR-005 decision 6: a bounded queue and a writer for each output, a queue of 1000 events, daemon writer threads, and an exit deadline of 5 seconds. The owner confirmed the queue size in the assessment.
- **Completion criteria:**
  - 100 events written while the output is a pipe that nobody reads complete before the pipe is read (AC18).
  - More events than the queue size give one F04 line, dropped events, and a caller that does not wait (AC21).
  - A slow output gets all 100 events before a normal exit. A never-accepting output ends the process within 5 seconds plus a test tolerance of 1 second (AC22).
  - Standard output has only events, and standard error has no text other than the report of F04 (O04; a test names O04). The report of F01 is tested in ISSUE-008.
- **Verification evidence:** Unit tests that name AC18, AC21, and AC22, with a real pipe or a blocking stream, not a fake that returns at once. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:high`, `impact:operations`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-003. It is added when those issues close (see "Label waves").
- **Documentation impact:** Queue size, drop behavior, exit wait, and the loss of queued events at an abnormal end (F07).
- **Migration and rollout impact:** The process gets one writer thread for each output. The shutdown operation is named at implementation.
- **Security and privacy impact:** None. The reports contain no event data.
- **Assumptions and accepted risks:** Events in the queue are lost when it is full, when the process ends abnormally, and after the exit wait (SPEC-003 residual risk). Log events are not audit records (PRD-002 Q8).
- **Size-gate result:** `pass`. Its three criteria share one mechanism. Threads and exit behavior carry the risk of this leaf. For this reason it has its own pull request.

### ISSUE-008: Report output failures once and keep working

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** A failed output never makes an error reach the caller, gives one report in each run of the process, and does not stop another output.
- **PRD requirements:** PRD-002-R10 (failure part), R11. Also Q04.
- **Specification acceptance criteria:** AC17, AC19, AC20, AC35.
- **Included scope:**
  - No error reaches the consumer when a write fails (F01).
  - One report on standard error in the form of F01 at the first failure of an output in a run, and none after a recovery or a later failure (F01, F02, W4).
  - Later writes try a failed output again (W4).
  - One failing or blocked output does not stop or change another output (F05), with a way for a test to add a second output without a public API.
  - Documentation of the report rule, the second-failure limit, and the failure behavior.
- **Excluded scope:** Additional outputs for a consumer (siblings A2 and D). The queue (ISSUE-007).
- **Dependencies:** ISSUE-007.
- **ADR constraints:** ADR-005 decision 6: a write that fails is reported once for each output and each run, and the writer continues with the next event.
- **Completion criteria:**
  - 100 events written while each write fails complete with no error (AC17).
  - 10 failing writes, then a recovery, give exactly one report line, and the new event is written with no new report (AC19).
  - Writes that fail, then succeed, then fail again give exactly one report for the run (AC35).
  - A second test output gets all 100 events while the first fails (AC20).
  - When standard error also fails, no report is written and no error reaches the caller (F01; a test names F01).
  - When the start step ran with standard output already closed, the first write gives the report of F01 and no error reaches the caller (F09; a test names F09).
- **Verification evidence:** Unit tests that name AC17, AC19, AC20, and AC35, and tests that name F01 and F09 for the two edge cases. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:feature`, `area:utils`, `risk:medium`, `impact:operations`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-007. It is added when those issues close (see "Label waves").
- **Documentation impact:** The failure report and its once-in-each-run rule.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The report contains the output name and the error type only (SPEC-003 "Security and privacy").
- **Assumptions and accepted risks:** An output that fails a second time in one run gives no second report (SPEC-003 residual risk, OQ11).
- **Size-gate result:** `pass`.

### ISSUE-009: Fail the build on direct library imports

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** The repository check fails when code outside `elims-utils` imports the underlying logging library, and it names the file and the line.
- **PRD requirements:** PRD-002-Q02 (the requirement R02 is verified by it).
- **Specification acceptance criteria:** AC25.
- **Included scope:**
  - The ruff rule `TID251` and a banned-API entry for the library, in the lint configuration of the root `pyproject.toml`.
  - Per-file ignores in the root `pyproject.toml` for `packages/elims-utils/src/**`, `packages/elims-utils/tests/**`, and `backend/app/logging.py`. The line of the last entry has a comment that sibling outcome C removes it (K01, K01a, K01b).
  - The known limit about dynamic imports (K01c) and a short note of the check and its allow-list entry, in the documentation under `packages/elims-utils/docs/`.
- **Excluded scope:** A new tool, a new CI job, a change of `.github/workflows/`, and a scan of files that are not Python. Any change of `backend/`.
- **Dependencies:** None.
- **ADR constraints:** The assessment AQ6: the existing `ruff check` step of the `python` CI job runs the check. The per-file ignores stay in the root `pyproject.toml`, because a table in a package replaces the root table for that package.
- **Completion criteria:**
  - An import in `backend/app`, in `backend/tests`, and in the tests of another package fails the check with the file and line (AC25).
  - An import in `packages/elims-utils/src` or in `packages/elims-utils/tests` passes (AC25).
  - The entry `backend/app/logging.py` passes, and its line has the comment of K01b (AC25).
  - The existing `S101` ignores for tests still work.
- **Verification evidence:** A test in `packages/elims-utils/tests/`. At test time it reads the real root `pyproject.toml` and copies it to a temporary directory, so it never uses a stale copy. It creates the sample files of AC25 in that directory, runs `ruff check`, and reads the result. When the root `pyproject.toml` does not exist, for example when the package is tested outside the repository, or when `ruff` cannot run, the test skips and states the reason. This keeps `elims-utils` buildable and testable alone (AC28). CI always runs from a checkout, so the test runs there. No sample file is committed outside `packages/elims-utils/`. The diff of the root `pyproject.toml`, limited to the lint configuration. The output of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:maintenance`, `area:repository`, `area:utils`, `risk:medium`, `rdy-to-implement`.
- **Documentation impact:** The note of the check and its allow-list entry in the documentation under `packages/elims-utils/docs/`.
- **Migration and rollout impact:** The check passes in the current repository only because of the entry for `backend/app/logging.py`. Sibling C removes it.
- **Security and privacy impact:** None.
- **Assumptions and accepted risks:** The verified item about the placement of the per-file ignores (SPEC-003) is checked again by AC25.
- **Size-gate result:** `pass`. A pull request title for this leaf uses the type `chore` and the scope `repository`.

### ISSUE-010: Document the logging capability for the release

- **Type:** `leaf`
- **Parent:** ISSUE-001
- **Outcome:** A reader finds the complete documentation of the capability, and a record shows that the combined change is ready for release.
- **PRD requirements:** PRD-002-R12, and Q01, Q05. Also the constraint that no consumer adopts the capability before sibling B.
- **Specification acceptance criteria:** AC24, AC26, AC27, AC29.
- **Included scope:**
  - The change of `packages/elims-utils/docs/architecture.md`: the package owns the logging capability, the application gives the values, and the package does not own application configuration.
  - The completion of the documentation of `elims-utils` so that it has each item of K06 and E11, and the statement of the sensitive-data limit (AC27). The earlier leaves write their parts. This leaf fills the gaps.
  - A navigation entry in the root `mkdocs.yml` only for a page that this leaf adds itself (AD02). The leaves that add a page add their own entries. The strict MkDocs builds pass.
  - A "Release readiness" section in the pull request description of this leaf. It has the list of files of the combined change set against AD02 and AD03 (AC29), the map of tests to requirements with the coverage figure (AC26), and the reading of the Release Please pull request (AC24).
  - AC24 is read on the Release Please pull request after the pull request of this leaf merges, because that pull request exists only after the merges. The result is posted as a comment on this issue before it is closed. The issue is closed by hand, not by the merge. The pull request of this leaf uses no closing keyword for this issue.
- **Excluded scope:** New behavior. A change of a version, of `CHANGELOG.md`, or of the release files. A merge of the Release Please pull request. The independent technical verification of the Chapter 6 gate.
- **Dependencies:** ISSUE-002 to ISSUE-009.
- **ADR constraints:** The assessment lists the change of `packages/elims-utils/docs/architecture.md` as a documentation obligation of the change.
- **Completion criteria:**
  - The documentation has each item of K06 and E11, and the architecture page states the ownership of the package (AC27).
  - The "Release readiness" section lists each changed file of the combined change set, each in a path that AD02 allows, and no path of AD03 (AC29).
  - The section maps each `Must` requirement of PRD-002 to at least one automated test and gives a coverage figure of at least 80% (AC26).
  - The comment on this issue records that the Release Please pull request shows `feat` commits, an "Unreleased" changelog entry, exports from `elims_utils`, and a minor version (AC24).
  - The strict MkDocs builds for the repository and for `elims-utils` pass.
- **Verification evidence:** The diff of `packages/elims-utils/docs/` and `mkdocs.yml`. The "Release readiness" section of the pull request description. The comment on this issue with the reading of the Release Please pull request. The output of the strict MkDocs builds and of the required Python checks of `CLAUDE.md`.
- **Planned labels:** `type:documentation`, `area:utils`, `area:documentation`, `risk:low`, `impact:documentation`. The label `rdy-to-implement` is not applied at publication, because the leaf depends on ISSUE-002 to ISSUE-009. It is added when those issues close (see "Label waves").
- **Documentation impact:** The architecture page and the completeness of the usage and API pages.
- **Migration and rollout impact:** The Release Please pull request must not be merged until this issue is closed.
- **Security and privacy impact:** The documentation states that the capability does not protect sensitive data until sibling B, and that consumers must not adopt it before then.
- **Assumptions and accepted risks:** It owns the `[ACCEPTED-RISK]` item that consumers adopt only after sibling B is approved. Its closing comment states the reassessment event and its owner (see "Assumption and risk ownership").
- **Size-gate result:** `pass`. It has one deliverable: the documentation and the release readiness record. It adds no behavior.

## Uncovered or duplicate scope

- **Uncovered:** None. All 36 acceptance criteria and all 6 quality expectations have a primary leaf.
- **Duplicate:** None. Each criterion has one primary leaf. The supporting issues share only the verification of the same behavior.
- **Outside the plan:** The sibling outcomes A2, B, C, D, and E. The status of SPEC-002, ADR-005, and ADR-006 for the siblings.

## Open planning questions

None for the decomposition. The owner decided the granularity, the documentation placement, the release constraint, the split of the first leaf, and the publication of `rdy-to-implement` in waves on 2026-11-29. The owner first chose to publish the label on all nine leaves at once. The independent review showed that this conflicts with the rule that a blocked leaf carries no label, so the plan uses waves. One decision remains for plan approval: whether to accept the residual risk that a person merges the Release Please pull request early (see "Assumption and risk ownership"). The release hold is a manual control. The plan does not assign people, priorities, milestones, or releases, and it gives no estimate.

## Assumption and risk ownership

| Item | State | Owning leaf | Verification, mitigation, or reassessment | Required gate |
| --- | --- | --- | --- | --- |
| Thread context rules for tasks and threads on Python 3.13.3, 3.14.2, and the free-threaded build | Verified | ISSUE-005 | AC15 on each run, and the Python 3.14 CI job. Reassess when the Python version changes. | Merge of ISSUE-005 |
| Root level, propagation, and Uvicorn logger defaults | Verified | ISSUE-004 | AC33 and AC34 on each run. Reassess when Uvicorn or Python changes its defaults. | Merge of ISSUE-004 |
| Redirected standard output uses `cp1252` on Windows | Verified | ISSUE-003 | AC36 on each run. | Merge of ISSUE-003 |
| `uv.lock` changes only in the `elims-utils` entry | Verified | ISSUE-002 | The diff of `uv.lock`, generated with uv 0.13.7. | Merge of ISSUE-002 |
| Ruff per-file ignores work in the root `pyproject.toml` and not in a package | Verified | ISSUE-009 | AC25. Reassess when uv or ruff changes its configuration rules. | Merge of ISSUE-009 |
| The Release Please pull request is merged before ISSUE-010 closes, so that an incomplete capability is published | Risk, mitigated by the release hold on ISSUE-001. It is not accepted. | ISSUE-010 | The hold is stated in ISSUE-001 and ISSUE-010. ISSUE-010 reads the Release Please pull request before it closes (AC24). The owner decides at plan approval whether to accept the residual risk that a person merges it early. | Closure of ISSUE-010. The decision of the owner at plan approval. |
| Consumers adopt the capability only after sibling B is approved, and a person enforces this | [ACCEPTED-RISK] | ISSUE-010 | AC29 checks that the change set touches no consumer. The reassessment happens after this plan closes. Owner: Fabien Meyer. Place: the approval of the PRD of sibling B, or the first change that adopts the capability, whichever comes first. The closing comment of ISSUE-010 records this. | Closure of ISSUE-010 for the check. The approval of sibling B for the reassessment. |

## Approval

Fabien Meyer approved this plan on 2026-11-29 with the explicit statement "I approve the ISSUE-PLAN-002 plan". The approval covers the hierarchy, the criteria mapping, the dependency order, the label waves, and the issue drafts of version 5. It follows the passing issue review in `docs/product/issues/approved/ISSUE-PLAN-002-issue-review.md`.

The approval does not accept the residual risk that a person merges the Release Please pull request before ISSUE-010 closes. That risk stays "mitigated, not accepted" until the owner decides it. The approval does not authorize implementation and publishes nothing to GitHub.

- **Version 1, 2026-11-29.** The first independent issue review returned `revise-issue-plan` with five blocking findings (B1 to B5).
- **Revision, 2026-11-29 (version 2).** The revision moves the exception rule for standard logging records into ISSUE-006, with a dependency on ISSUE-004 (B1). It moves the note and the sample files of ISSUE-009 inside `packages/elims-utils/` (B2). It defines the deliverable and the evidence of ISSUE-010 (B3). It assigns the documentation of K06 item 10 and of ST04 (B4). It adds atomic criteria to ISSUE-003 (B5). It applies the non-blocking findings N2 to N6. The owner chose to keep AC24, AC26, and AC29 in ISSUE-010 on 2026-11-29. The second independent issue review returned `revise-issue-plan` with two blocking findings.
- **Revision, 2026-11-29 (version 3).** The revision splits the first leaf into ISSUE-002 (the dependency, AC02, AC23, AC28) and ISSUE-003 (the events, AC01, AC07, AC09, AC10, AC11, AC32, AC36), so that each leaf passes the size gate. The later leaves move up by one number. ISSUE-004 owns ST06 for all events (N1). The repository check test reads the real root configuration at test time and skips when it is absent, so that the package builds and tests alone (B1). ISSUE-007 has a criterion for O04 (N2). ISSUE-010 no longer owns navigation entries of other leaves (N3). The risk of an early merge of the Release Please pull request has its own row (N4). ISSUE-006 names the public way to attach an exception (N5). The third independent issue review returned `revise-issue-plan` with one blocking finding.
- **Revision, 2026-11-29 (version 4).** The revision moves AC10 wholly to ISSUE-005, because it needs a scope, and keeps the reserved-name rule for named fields in ISSUE-003 (B1). ISSUE-003 has 6 criteria and ISSUE-005 has 6. It adds the standard-error criterion of AC07 (N1), the branch type of ISSUE-002 (N4), the label notes (N2, N3), the interim write behavior (N5), the documentation of the exception call (N6), the skip of the repository check test without `ruff` (N7), and the alignment of the open decision (N8). The owner chose the publication of `rdy-to-implement` on all nine leaves at once. The fourth independent issue review returned `revise-issue-plan` with two blocking findings.
- **Revision, 2026-11-29 (version 5).** The revision publishes `rdy-to-implement` in waves and not on all nine leaves, because a blocked leaf carries no label (B1). The earlier choice of the owner conflicted with this rule. It adds the criterion and the test for ADR-005 decision 4 to ISSUE-003 (B2), and the labels `impact:privacy` and `impact:operations` to ISSUE-003 and ISSUE-004 (N4). It restricts the O04 test of ISSUE-007 to the report of F04 (N3), and states that the pull request of ISSUE-010 uses no closing keyword (N2). The fifth independent issue review returned `pass` with no blocking finding. The report is `docs/product/issues/approved/ISSUE-PLAN-002-issue-review.md`.

The next stage is publication with `/github-issue-publisher`. The approval of this plan does not authorize implementation. A leaf becomes eligible for implementation only when its authoritative GitHub issue has the exact `rdy-to-implement` label. The publisher applies the label only to the leaves that have no open dependency, in the waves of "Label waves". A leaf that depends on an open issue does not carry the label.

## Label waves

The label `rdy-to-implement` is the implementation gate. It is applied by `/github-issue-publisher` after a passing issue review and your explicit approval, and only to a leaf without an open dependency.

| Wave | Leaves | Condition |
| --- | --- | --- |
| 1 | ISSUE-002, ISSUE-009 | At publication. They have no dependency. |
| 2 | ISSUE-003 | ISSUE-002 is closed. |
| 3 | ISSUE-004, ISSUE-007 | ISSUE-003 is closed. |
| 4 | ISSUE-005, ISSUE-006, ISSUE-008 | ISSUE-005 and ISSUE-006 need ISSUE-003 and ISSUE-004 closed. ISSUE-008 needs ISSUE-007 closed. |
| 5 | ISSUE-010 | ISSUE-002 to ISSUE-009 are closed. |

Each wave after the first is a separate label step on the authoritative GitHub issues. It needs your approval, because the plan does not give it. The label step does not change the plan.

## GitHub publication

Published on 2026-11-29 to `FabienMeyer/elims` by the owner's explicit authorization, with `scripts/github_issue.py` of the issue publisher. Each issue has the stable marker `<!-- elims-issue-id: ISSUE-0NN -->`. The verdict is `published`: GitHub has exactly 10 issues from this plan, and #56 to #64 are native sub-issues of #55.

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-001 | #55 | <https://github.com/FabienMeyer/elims/issues/55> | None | `area:utils`, `type:tracking` | Verified 2026-11-29: title, marker, labels, open state |
| ISSUE-002 | #56 | <https://github.com/FabienMeyer/elims/issues/56> | ISSUE-001 (#55) | `area:utils`, `rdy-to-implement`, `risk:high`, `type:maintenance` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-003 | #57 | <https://github.com/FabienMeyer/elims/issues/57> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `impact:privacy`, `risk:high`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-004 | #58 | <https://github.com/FabienMeyer/elims/issues/58> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `impact:operations`, `risk:high`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-005 | #59 | <https://github.com/FabienMeyer/elims/issues/59> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `risk:medium`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-006 | #60 | <https://github.com/FabienMeyer/elims/issues/60> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `impact:privacy`, `risk:medium`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-007 | #61 | <https://github.com/FabienMeyer/elims/issues/61> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `impact:operations`, `risk:high`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-008 | #62 | <https://github.com/FabienMeyer/elims/issues/62> | ISSUE-001 (#55) | `area:utils`, `impact:documentation`, `impact:operations`, `risk:medium`, `type:feature` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-009 | #63 | <https://github.com/FabienMeyer/elims/issues/63> | ISSUE-001 (#55) | `area:repository`, `area:utils`, `rdy-to-implement`, `risk:medium`, `type:maintenance` | Verified 2026-11-29: title, marker, labels, open state, and native parent |
| ISSUE-010 | #64 | <https://github.com/FabienMeyer/elims/issues/64> | ISSUE-001 (#55) | `area:documentation`, `area:utils`, `impact:documentation`, `risk:low`, `type:documentation` | Verified 2026-11-29: title, marker, labels, open state, and native parent |

Only ISSUE-002 (#56) and ISSUE-009 (#63) carry `rdy-to-implement` (wave 1). The later waves of "Label waves" are separate label steps. They need the approval of the owner.

**Publication notes.** The first creation call reported a failed marker check, because the search index of GitHub lagged behind the new issue. No issue was duplicated. The bodies came from the issue drafts of this plan, with a source note. The published bodies are not stored in the repository.

```yaml
context-report:
  input-files: 1
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 51426
  estimated-output-tokens: 12857
  exact-context-used: unavailable
```
