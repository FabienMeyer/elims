---
id: ADR-005
title: Shared logging library and pipeline in elims-utils
status: accepted
date: 2026-11-28
decision_makers: [Fabien Meyer]
related_prd: PRD-002
related_specifications: [SPEC-002]
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
---

## Context

SPEC-002 requires one shared logging capability in `elims-utils`. The backend, the domain packages, and `elims-cli` use it. It must hide the underlying library (PRD-002-R05), run one pipeline in each process (R06), and not change the logging setup of the application that imports a package (R07). It must also take in events from the standard logging module (R08), protect sensitive data before every output (R40 to R52), and never stop or hold the work that writes an event (R54, R55).

Facts that shape this decision, read on 2026-11-28:

- The backend uses structlog directly (`backend/app/logging.py`, dependency `structlog>=25.5,<27`).
- `elims-utils` has no runtime dependency. Its architecture note says it holds generic helpers only, and no application configuration. `elims-com` depends on it with the range `>=1.0,<2`.
- Uvicorn and Alembic write through the standard logging module. `backend/alembic.ini` installs its own plain-text console handler, and `backend/app/alembic/env.py` loads it with `fileConfig`. The backend image starts Uvicorn with `--no-access-log`.
- The repository uses Python 3.13, strict `mypy`, and `uv` with a lowest-direct-versions CI job.

This ADR decides AQ1, AQ2, AQ3, AQ5, and AQ13 of SPEC-002. It also records the constraints for AQ4 and AQ6 to AQ8. The log store, the collector, and the web server log format are in ADR-006.

## Decision drivers and constraints

- One pipeline for events from ELIMS code and from third-party libraries (SPEC-002 C06).
- A package must not change global logging state of its host (C05, R07).
- No consumer outside `elims-utils` may import the underlying library (K01, R05).
- Protection must run on every event, must fail closed, and must not be removable (P07 to P11).
- An output failure or a slow output must not stop or hold the caller, and must not stop the other outputs (F02, F03, R57, AC80).
- A slow output must not hold the process at exit for more than 5 seconds (O18, AC81).
- Context must follow asynchronous tasks and the threads that the application framework starts for the work of a scope. It must not follow a thread that code starts itself (X04, B11, OQ23, AC82).
- `elims-utils` must not depend on a web framework (K04) and must build and pass its tests alone (K05).
- The release that adds the capability must be a minor version (K03).

## Considered alternatives

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| A1. structlog (owner preference). | Already used in the backend. Processor chain suits masking. Console renderer with color. Documented way to share one chain with the standard logging module. | One new dependency for `elims-utils`. Its file handler is the standard one, which rotates by size and count, not by age (S06 needs our own code). | High while the library stays behind the public API (R05). |
| A2. loguru (original idea). | Rotation by size and age built in. | Not used in ELIMS. One global logger, which fits shared packages less well. Standard-library bridge needs extra code. The backend must leave structlog. | Same as A1. |
| A3. Standard library only. | No dependency. | We write the JSON output, color, context, and masking. The most code to own and test. | High. |
| B1. The library is a required dependency of `elims-utils` (owner choice). | One pipeline is guaranteed. Simple install. | Every package that uses `elims-utils` receives the library. A change of its version range affects all consumers. | Medium. Moving it later to an optional extra breaks consumers that rely on it. |
| B2. The library is an optional extra (`elims-utils[logging]`). | The base package stays free of dependencies. | A consumer that forgets the extra fails at import. This puts R06 at risk. | Medium. |
| C1. One bounded queue and one writer thread for each output. | The caller does not wait for an output. A blocked output holds its own writer only, so the other outputs continue (R57). Fits the standard handlers. | One thread for each output in each process. Events in a queue can be lost at exit. | High. |
| C3. One bounded queue and one listener thread for all outputs. | One thread. | A blocked write holds the listener. The working outputs get no events, and the shared queue fills. This breaks R57 and AC80. | High. |
| C2. Each output writes in the caller thread, inside a guard that catches errors. | No thread. | A blocked pipe or a slow output holds the caller. This breaks F03. | High. |
| D1. The standard logging module is the transport. ELIMS events and third-party events meet in one handler set on the root logger. | Gives one pipeline (R06, R08) without a second library. | The configuration step replaces handlers of the root logger and of the loggers of known servers (Uvicorn, Alembic). | Medium. |
| D2. A separate pipeline for ELIMS events and a bridge handler for the standard logging module. | Less change to the root logger. | Two chains can drift. Two protections to test. | Medium. |

## Decision

The owner chose A1 and B1. The other decisions are proposals that the owner reviews with this ADR.

1. **Library (A1, owner choice).** `elims-utils` uses structlog under its public API. No code outside `packages/elims-utils/src` imports it (SPEC-002 K01).
2. **Dependency (B1, owner choice).** `elims-utils` lists structlog as a required dependency with the same range as the backend today, `>=25.5,<27`. The backend removes its own structlog dependency and lists `elims-utils` instead. The release is a minor version (K03).
3. **Transport (D1, proposal).** The standard logging module is the transport. After configuration, one handler set on the root logger receives the events of ELIMS code and of every other library. Servers that install their own handlers (Uvicorn, Alembic) give up those handlers at configuration, so that their events reach the root logger (SPEC-002 B05, B06, C06).
4. **No global state before configuration (proposal).** `elims-utils` does not call the global configuration of structlog and does not use the context variables of structlog. It builds its own logger and keeps its own context variable (a `contextvars` variable). This variable follows asynchronous tasks. It also reaches the worker threads that the application framework starts, because the framework copies the context of the caller into them (the backend runs synchronous routes this way). A thread that code starts with `threading.Thread` starts with an empty context on Python 3.13, so it does not receive the fields (X04). Both facts come from the Python and framework documentation and were not run. AC82 proves the first, and a test for X04 proves the second. Before configuration, its events go to the standard logging module as logger records with the component as logger name (C05). A host application that uses structlog itself is not affected.
5. **Order of work for one event (proposal).** The caller thread does the work that depends on the caller: merge the context of the scope, find the component, and apply the protection (X05). This work must finish before the event enters a queue. Because the context is merged in the caller thread, the context variable need not reach the writer threads. The writer thread of each output renders the protected event for that output and writes it. A failure in the protection gives the marker for one value, or a withheld event (P10, P11).
6. **Non-blocking outputs (C1, proposal).** Each output has its own bounded queue and its own writer thread. The caller puts the protected event into the queue of each active output and never waits for a write.
    - **Full queue (O17, F14).** The size of each queue is a fixed value of 1000 events. It is not a setting. The package documentation states it. When a queue is full, the new event is dropped for that output only. The capability writes one line on standard error for each run of the process, in the form of F14. The size of 1000 is a proposal. The owner may change it.
    - **Failed write (F02, F03).** A write that fails is reported once for each output and each run of the process (F02). The writer thread continues with the next event.
    - **Exit (O18, AC81).** The package provides one shutdown operation and calls it when the process exits normally. The writer threads are daemon threads. The operation asks each writer to flush its queue and waits for all of them with one deadline of 5 seconds. It does not wait longer. A writer that does not finish before the deadline is abandoned, and its events are lost. A write that never returns cannot hold the process.
7. **Components (proposal).** For ELIMS code, the component is the top-level import name of the module that writes the event, found without action by the caller. For standard logging records, it is the first part of the logger name (E05). The import name of the backend modules is `app`, but E05 requires `backend`. The backend therefore gives the component `backend` when it configures logging, and this value replaces the import name for the events of backend code.
8. **Protection (proposal).** One chain step does protection by name (P01 to P03), then by pattern (P04). The protected names live in one registry inside `elims-utils` that only accepts additions (P06, P08). The check for a name normalizes the field name and tests whether it equals a protected name or ends with one (P02). A registry entry is therefore a normalized name, and the check does not need a list of all field names. Patterns must run in time that is linear in the text length, so that a long attacker-supplied message cannot hold the caller.
9. **Files (proposal).** The standard rotating file handler rotates by size and count (S04, S05). A small amount of our own code deletes files older than S06 days at start-up and at each rotation, and sets owner-only access on Linux and macOS (O09, O13).
10. **Terminal (proposal).** The console renderer shows color only when standard error is an interactive terminal and `NO_COLOR` is empty (O05). Whether a Windows terminal needs an extra Windows-only dependency is a delivery fact. The implementation confirms it with AC26. If a dependency is necessary, it is limited to Windows.
11. **Names.** The public function and class names are decided at implementation. They must follow the public API rules of the package.

## Consequences

### Positive

- One pipeline for ELIMS and third-party events, with one protection and one context.
- The library is hidden. A later change of library changes `elims-utils` only.
- The backend loses its own logging setup. The packages need no setup.
- The caller never waits for an output.

### Negative

- Every package that uses `elims-utils` receives structlog, and its version range is part of the compatibility of `elims-utils`.
- We own the age-based deletion code, the owner-only file code, and the protection code.
- One writer thread for each active output runs in each process that configures logging.
- The configuration step takes over the handlers of the root logger.

### Risks

- A bad pattern can cost much time on long text. Tests must include long and hostile inputs.
- Events in a queue are lost when the queue is full, on a crash, when shutdown is not called, and when a writer does not finish in 5 seconds at exit. This is acceptable, because log events are not audit records (PRD-002 Q8).
- Replacing handlers of Uvicorn and Alembic can hide their events if the order of start-up is wrong. AC20 and AC21 must cover it.
- Context must be captured in the caller thread. A step that runs in the output thread would see the wrong context. AC38 to AC41 must cover it.
- The rule that a new thread starts with an empty context is true for Python 3.13 with the default build. A different Python version or interpreter option can change it (X04). A test for X04 detects this.
- A new structlog major version can break the range. The lowest-direct-versions CI job and the upper bound reduce this risk.

## Migration and compatibility

- `utc_now` and its import path do not change (SPEC-002 K02). The new API is a minor-version addition.
- `backend/pyproject.toml` removes `structlog` and adds `elims-utils`. `backend/app/logging.py` stops importing structlog. The request middleware stays in the backend, because it depends on FastAPI.
- `backend/app/alembic/env.py` stops loading the logging sections of `alembic.ini`. The `migrate` service configures the logging capability as the application.
- `elims-com` keeps `elims-utils>=1.0,<2`. The `scripts/check_wheels.py` check installs the built wheels together and must pass before release.
- `packages/elims-utils/docs/architecture.md` must change. It must say that the package owns the logging capability, that the application gives the values, and that the package does not own application configuration.

## Security and operations

- No new network access. Settings come from environment variables (SPEC-002 S01 to S07) and contain no secret.
- Protection and its fail-closed behavior are part of the contract (P07 to P11). The level `debug` does not change them.
- structlog is the only new runtime dependency on Linux and macOS. A Windows-only dependency can be added if AC26 needs it (decision 10). `uv.lock` pins each of them. The dependency audit in CI applies to it.
- Operators change level, outputs, and file limits with environment variables. A wrong value stops the process at start-up (F01).
- The writer threads, the queue size, and the exit wait of 5 seconds are not settings in this release.

## Verification

- Unit tests in `elims-utils` cover SPEC-002 AC01, AC05 to AC15, AC22 to AC55, AC71, AC73, AC74, and AC79 to AC81.
- Backend tests cover AC02, AC04, AC16 to AC21, AC40, AC53, and AC82.
- Tests run with the lowest allowed structlog version and with the newest one.
- Tests use long and hostile text for the patterns, and a blocked output for AC54.
- AC80 uses one output that never accepts data and one output that works. It writes more events than the documented queue size of 1000. It checks that the second output has all its events, and that standard error has exactly one line in the form of F14.
- AC81 uses an output that never accepts data and checks that the process exits no later than 5 seconds after its work ends. A second run uses a slow output that works and checks that all 100 events arrive.
- A test for X04 starts a thread with `threading.Thread` inside a scope and checks that its events have no field of the scope.
- `scripts/check_wheels.py` passes with the new dependency.
- The repository check for K01 is in the assessment for SPEC-002.

## Approval

Accepted by Fabien Meyer on 2026-11-28 (version 2, with the revision below).

- **Version 1, 2026-11-28.** Fabien Meyer accepted it with the statement "I approve ADR-005, ADR-006 and the SPEC-002 assessment".
- **Version 2, 2026-11-28.** The ADR was revised to match SPEC-002 version 3 and the product review. The drivers now include the worker threads of the framework (X04, OQ23) and the exit wait (O18). Decision 4 states how the context reaches the worker threads. Decision 6 now gives each output its own queue and writer thread (alternative C3 is added and rejected), a queue size of 1000 (O17), the report of F14, and an exit wait of 5 seconds. Decision 7 maps the backend to the component `backend` (E05). Decision 8 states the matching of P02. The verification lists include AC79 to AC82. The dependency statement allows the Windows-only dependency of decision 10. This reopened the acceptance.
- **Version 2, 2026-11-28.** Fabien Meyer accepted the revised ADR with the statement "I approve ADR-005 and ADR-006".

The approval covers this ADR only. It does not authorize implementation.

## Related documents

- `docs/product/requirements/draft/PRD-002-shared-logging-wrapper.md`
- `docs/specifications/proposed/SPEC-002-shared-logging-capability.md`
- `docs/decisions/accepted/ADR-006-log-store-collector-and-frontend-log-format.md`
- `docs/decisions/assessments/SPEC-002-assessment.md`
- `packages/elims-utils/docs/architecture.md`
- `backend/app/logging.py`

```yaml
context-report:
  input-files: 27
  input-bytes: 141600
  estimated-input-tokens: 35400
  output-bytes: 16425
  estimated-output-tokens: 4106
  exact-context-used: unavailable
```
