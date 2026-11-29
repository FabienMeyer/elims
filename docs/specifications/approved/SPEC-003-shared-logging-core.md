---
id: SPEC-003
title: Shared logging API and event pipeline in elims-utils
status: approved
owner: Fabien Meyer
created: 2026-11-28
updated: 2026-11-29
approved_by: Fabien Meyer
approved_at: 2026-11-29
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_prd: PRD-002
related_decisions: [ADR-005]
---

## Summary

This specification defines the externally observable behavior of the logging capability in `elims-utils`, as far as PRD-002 (revision of 2026-11-28, outcome A1) requires it. The capability gives Python code one way to write log events. It uses one pipeline for each process, one event shape, scoped context, a bridge for the standard Python `logging` module, and one output: standard output. A failed or blocked output never stops, fails, or delays the code that writes an event.

This specification covers only PRD-002. It replaces the scope of SPEC-002 that PRD-002 covers. SPEC-002 stays unchanged as the source for the sibling outcomes: A2 (settings and terminal output), B (protection of sensitive data), C (backend adoption), D (log files), and E (Grafana). Where this specification and SPEC-002 differ, this specification follows PRD-002. The main difference is the default output: PRD-002-R06 requires standard output, and SPEC-002 OQ2 chose a console on standard error.

This specification does not select the underlying logging library or define code names. It does not define protection of sensitive data. No consumer may adopt the capability until sibling outcome B is approved (AD01). Choices that need architecture shaping are in "Architecture questions".

## Terms and representations

| Domain term | Meaning | Model, API, or UI representation | Boundary example |
| --- | --- | --- | --- |
| Logging capability | The behavior that `elims-utils` supplies so that Python code can write log events. | Public API exported from `elims_utils`. Names are decided at implementation. | `elims_utils.utc_now` is not part of it. |
| Event | One log record: a level, a message, and named fields. It may carry an exception. | One JSON object on one line in the output. | A call that writes below the minimum level makes no event in the output. |
| Message | The fixed text of an event. | The key `event`. | A message with variable data is allowed, but the documentation tells callers to use named fields. |
| Named field | A key and value that a caller gives with one event. | A top-level key in the event. | A field named `level` is a named field with a reserved name (E07). |
| Context field | A key and value that a caller attaches to a scope. | A top-level key in each event of the scope. | A field with the same name as a named field loses (E08). |
| Scope | A bounded unit of work, for example one request, in which context fields apply. | An open and close pair, or a block, in the public API. | After the scope closes, its fields do not appear. |
| Component | The part of ELIMS that wrote the event. | The key `component`. | For the root logger of the standard logging module, it is `root`. |
| Application | The program that owns the process and starts the pipeline. | The code that calls the start step. | A package is not an application. |
| Package | A Python library that an application imports. | An import name, for example `elims_database`. | A package never calls the start step (ST04). |
| Consumer | Code that writes events through the capability: the backend, a domain package, or `elims-cli`. | A caller of the public API. | A third-party library that uses the standard logging module is not a consumer. It is a source of events. |
| Pipeline | The one path that every event of a process follows to its output. | Internal. One pipeline for each process. | Two processes have two pipelines. |
| Output | A destination of the pipeline. | In this release: standard output only. | Standard error carries reports only (O04). |
| Start step | The one operation that an application calls to start the pipeline. | A function in the public API. | Importing the package does not start the pipeline (ST02). |
| Standard logging module | The Python standard-library `logging` module. | Not changed by ELIMS code before the start step (ST03). | A host handler on the root logger stays in place when an ELIMS package is imported (AC04). |
| Underlying logging library | The library that the capability uses internally. Consumers must not depend on it. | Not visible in the public API. | An import of it outside `elims-utils` fails the repository check (K01). |
| Report | A fixed line that the capability writes on standard error when an output fails or events drop. | A line of text with the prefix `ELIMS logging:`. | A report is not an event. |
| Run of the process | The time from the first start step in a process to the exit of that process. | Not represented. It bounds the reports (F01, F04). | An output that fails, recovers, and fails again in one run gives one report. |
| Root-reaching record | A record that the standard logging module passes to the handlers of the root logger. | Not represented. It bounds the bridge (ST05). | A record of a logger with `propagate` set to false is not a root-reaching record. |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PRD-002-R01 | Business rules ST01, K03, K04 | AC01, AC02, AC24, AC32 |
| PRD-002-R02 | Business rules K01 to K01c | AC01, AC25 |
| PRD-002-R03 | Business rules ST01, ST05, ST06, ST08 | AC03, AC08, AC33 |
| PRD-002-R04 | Business rules ST02, ST03, ST04 | AC04, AC31 |
| PRD-002-R05 | Business rules ST05, ST08, ST09, L03 | AC05, AC06, AC33, AC34 |
| PRD-002-R06 | Business rules ST07, O01 | AC07 |
| PRD-002-R07 | Business rules E01 to E11 | AC09 to AC12, AC30, AC36 |
| PRD-002-R08 | Business rules X01 to X04 | AC13 to AC15 |
| PRD-002-R09 | Business rules X05 | AC16 |
| PRD-002-R10 | Business rules E01, O02, O03; Failure behavior F01, F03, F04 | AC17, AC18, AC21, AC22, AC36 |
| PRD-002-R11 | Failure behavior F01, F02, F05 | AC19, AC20, AC35 |
| PRD-002-R12 | Business rules K02, K03, K03a, K03b | AC02, AC23, AC24 |
| PRD-002-Q01 | Verification plan | AC26 |
| PRD-002-Q02 | Business rules K01 to K01c | AC25 |
| PRD-002-Q03 | Business rules X05 | AC16 |
| PRD-002-Q04 | Failure behavior F01 to F05 | AC17 to AC22, AC35 |
| PRD-002-Q05 | Business rules K06 | AC27 |
| PRD-002-Q06 | Business rules K05 | AC28 |

All 12 PRD requirements and all 6 quality expectations are covered. The constraint in PRD-002 that no consumer adopts the capability before sibling outcome B is approved is rule AD01. Rules AD02 and AD03 bound the change set (AC29).

## Workflows and state transitions

### W1. Start the pipeline

1. A consumer imports `elims_utils` or an ELIMS package. Nothing in the standard logging module changes (ST02).
2. Until the start step, events of ELIMS packages go to the standard logging module (ST03).
3. The application calls the start step. It takes no setting (ST07).
4. The start step replaces the handlers of the root logger with the pipeline and sets the level of the root logger to `info`. It changes no other logger (ST08).
5. From then on, each event of ELIMS code and each root-reaching record goes through the pipeline to standard output (ST05).
6. A logger that does not propagate to the root logger stays outside the pipeline (ST09).
7. A second call has no effect (ST06).

### W2. Write an event

1. A consumer writes an event with a level, a message, and named fields. It may attach an exception.
2. If the level is below `info`, the event is discarded (L02).
3. The capability adds `timestamp`, `level`, and `component`, and the context fields of the current scope (E02 to E08).
4. It makes the text form of each value that is not a JSON type (E09).
5. It puts the event in the queue of the output. The caller continues at once (O02).
6. The output writes the event. If the write fails, F01 applies.

### W3. Scope

1. A caller opens a scope with context fields (X01).
2. Each event of the scope carries the fields, also events of the standard logging module (X01).
3. A nested scope adds fields and may replace fields of the same name (X02).
4. The scope closes. Its fields stop (X03).

### W4. Output state

| From | Event | To |
| --- | --- | --- |
| Working, no report for this output in this run | A write fails | Failed. One report on standard error (F01). |
| Failed | A later write fails | Failed. No new report. |
| Failed | A later write succeeds | Working. No report (F02). |
| Working, after a recovery in this run | A write fails | Failed. No new report, because this output already has its one report in this run (F01). |

The capability tries each later event on a failed output.

### W5. Process exit

1. The process ends normally.
2. The capability writes the events that are in the queue. It waits at most 5 seconds (O03).
3. Events that are still in the queue after that time are lost. Events in the queue are also lost when the process ends abnormally.

## Business rules

### Start and pipeline

| ID | Rule |
| --- | --- |
| ST01 | The capability must provide one start step. An application must be able to call it to start the pipeline of its process. |
| ST02 | Import of `elims_utils` or of any ELIMS package must not add or remove a handler, and must not change the level, the propagation, or the disabled state of any logger of the standard logging module. |
| ST03 | Before the start step, or when the application never calls it, an event of an ELIMS package must go to the standard logging module with the logger name equal to the component. The capability must not add a handler or change a level in this state [OQ1]. |
| ST04 | A package must not call the start step. The documentation must state that the start step is only for applications. |
| ST05 | After the start step, each event of an ELIMS package and each root-reaching record must appear exactly once in the output of the pipeline. |
| ST06 | A second call of the start step in the same process must start no second pipeline and must not make an event appear twice [OQ5]. |
| ST07 | The start step must take no setting for the minimum level or for the output in this release. Level `info` (L02) and standard output (O01) are fixed [OQ7]. |
| ST08 | The start step must remove the handlers that the root logger has, and must give the root logger the pipeline as its only handler. It must set the level of the root logger to `info`. It must not add or remove a handler of any other logger. It must not change the level, the propagation, or the disabled state of any other logger [OQ10]. |
| ST09 | A record of a logger that does not propagate to the root logger does not reach the pipeline. Examples are the loggers `uvicorn` and `uvicorn.access` in the default configuration of Uvicorn. A logger that has its own handler and propagates also writes through its own handler. That output is not output of the pipeline. The documentation must state both limits. Sibling outcome C decides how the backend brings the events of Uvicorn and Alembic into the pipeline [OQ10]. |

### Levels

| ID | Rule |
| --- | --- |
| L01 | The levels, from low to high, are `debug`, `info`, `warning`, `error`, and `critical`. |
| L02 | The minimum level is `info`. An event below `info` must not reach the output. |
| L03 | A level number of the standard logging module must map to the highest level in L01 whose standard number is not above it: 10 `debug`, 20 `info`, 30 `warning`, 40 `error`, 50 `critical`. A number below 10 must map to `debug`. |

### Event shape

| ID | Rule |
| --- | --- |
| E01 | Each event in the output must be one JSON object on one line, ended by one line feed. The pipeline must write each event as UTF-8 bytes, whatever the encoding of the stream. A character that the encoding of the stream cannot show must not make the write fail [OQ13]. |
| E02 | `timestamp` must be the time of the event in UTC, in the form `YYYY-MM-DDTHH:MM:SS.ffffffZ`. |
| E03 | `level` must be one of the names in L01, in lowercase. |
| E04 | `event` must be the message. |
| E05 | `component` must be set with no action by the caller. For code of an ELIMS package, it must be the top-level import name of the module that writes the event. For an event of the standard logging module, it must be the first part of the logger name, for example `uvicorn`. For the root logger, it must be `root`. |
| E06 | Named fields and context fields must be keys at the top level of the event. |
| E07 | The keys `timestamp`, `level`, `event`, `component`, `error_type`, and `traceback` are reserved. A named field or a context field with a reserved name must be written under the key `field_<name>` [OQ4]. |
| E08 | When a named field and a context field have the same name, the named field must apply [OQ4]. |
| E09 | A JSON string, number, boolean, null, array, or object must be written as it is. Any other value must be written as its text form. When the text form cannot be made, the value must be written as the text `<unrepresentable>`, and the event must still be written. A failure of this kind must not reach the caller [OQ6]. |
| E10 | When an event carries an exception, `error_type` must be the name of the exception class. `traceback` must be an array with one item for each exception in the chain. Each item has `type` (the class name) and `frames`. `frames` is an array of objects with `file`, `line`, and `function`. The exception message, the source lines, and the local values must not be written [OQ2]. |
| E11 | The ELIMS documentation must define the event shape: each key, its type, the reserved keys, and an example of an event from a package and of an event from the standard logging module. It must state which keys another producer, for example the frontend, must set to follow the shape. |

### Context

| ID | Rule |
| --- | --- |
| X01 | A caller must be able to open a scope with context fields. Every event in the scope must carry them, from any component, including events of the standard logging module. |
| X02 | In a nested scope, the inner fields must be added to the outer fields. An inner field with the same name must apply. When the inner scope ends, the outer fields must apply again. |
| X03 | After a scope ends, its fields must not appear in events. |
| X04 | The fields of a scope must appear in the events of the task or thread that opened the scope, in tasks that `asyncio.create_task` starts in the scope, and in work that `asyncio.to_thread` runs in the scope. They must not appear in a thread that code starts with `threading.Thread`, and not in work that `loop.run_in_executor` runs [OQ3]. |
| X05 | Context fields of one scope must not appear in events of another scope that runs at the same time, in another task or in another thread. |

### Output

| ID | Rule |
| --- | --- |
| O01 | The output must be standard output, in the form E01. |
| O02 | The code that writes an event must not wait for the write. Events that wait for the output must be kept in a limited queue. The documentation must state the size of the queue. When the queue is full, the capability must drop the new event (F04) [OQ8]. |
| O03 | When the process ends normally, the capability must write the events that are in the queue before the process exits. It must wait at most 5 seconds. This wait starts after the work of the process ends. It does not delay an operation that writes an event (PRD-002-R10). |
| O04 | The capability must write nothing on standard output other than events. It must write nothing on standard error other than the reports F01 and F04. |

### Repository and compatibility

| ID | Rule |
| --- | --- |
| K01 | A repository check must fail when Python code imports the underlying logging library outside `packages/elims-utils/src` and `packages/elims-utils/tests`. The check covers the backend, the other packages, their tests, and the scripts [OQ14]. |
| K01a | The failure of the check must name the file and the line. |
| K01b | One more entry is allowed: `backend/app/logging.py`. The line of this entry in the check configuration must have a comment that states that sibling outcome C removes the entry. Any other use must fail [OQ9]. |
| K01c | The check finds import statements. It does not find a dynamic import, for example through `importlib` or `__import__`. This is a known limit. |
| K02 | The existing public API of `elims-utils`, `utc_now`, must keep its behavior and its import path. |
| K03 | The logging capability must be part of the public API that `elims_utils` exports. |
| K03a | The change must add an entry under "Unreleased" in `packages/elims-utils/docs/changelog.md`. |
| K03b | The change must not set a version. Its commit type must be `feat`, so that Release Please calculates a minor version in the release pull request (`docs/operations/releases.md`). |
| K04 | `elims_utils` must import and work when no web framework is installed. Its package metadata must not list a web framework. |
| K05 | `elims-utils` must build and pass its tests alone, with strict type checks. |
| K06 | The documentation must describe: use; the start step and the rule that only an application calls it (ST04); what the start step changes in the standard logging module (ST08); the event shape (E11); context scopes and the propagation rules (X04); the standard logging module bridge and its limits (ST09); the default output and the fixed level; the queue size (O02); the rule that each output reports a failure once in each run (F01); and how a package avoids a change of the application configuration. |
| AD01 | No consumer may adopt the capability before sibling outcome B is approved. |
| AD02 | The change that implements this specification may change only these paths [OQ12]: files under `packages/elims-utils/`; the `elims-utils` entry in `uv.lock`; the lint configuration in the root `pyproject.toml`; the `elims-utils` entries of the navigation in the root `mkdocs.yml`; and the documents of this release (PRD-002, SPEC-003, and `docs/decisions/assessments/SPEC-003-assessment.md`). |
| AD03 | The change must not change files under `backend/`, files of another package, `.github/workflows/`, `CHANGELOG.md`, `release-please-config.json`, `.release-please-manifest.json`, or any version field. Release Please writes the changelog and the versions (K03b) [OQ12]. |

## Inputs, outputs, and validation

### Inputs

- **Event:** a level, a message, and zero or more named fields. A caller may attach an exception.
- **Scope:** zero or more context fields.
- **Standard logging event:** any root-reaching record after the start step (ST05, ST09).
- **No setting.** This release has no operator setting. A2 adds them.

### Outputs

One event in the output, in this form:

```json
{"timestamp": "2026-11-28T10:15:02.418233Z", "level": "info", "event": "item_added", "component": "elims_database", "count": 2, "request_id": "0b9e4c1a-6f2d-4a7e-9c55-2f1d8e3b7a10"}
```

An event of the standard logging module, with an exception:

```json
{"timestamp": "2026-11-28T10:15:03.001002Z", "level": "error", "event": "connection lost", "component": "thirdparty", "error_type": "ConnectionError", "traceback": [{"type": "ConnectionError", "frames": [{"file": "thirdparty/client.py", "line": 88, "function": "send"}]}]}
```

A report on standard error (F01):

```text
ELIMS logging: output "stdout" failed (BrokenPipeError). Events for this output can be missing.
```

### Validation

- A value that is not a JSON type is written as its text form, or as `<unrepresentable>` (E09).
- A field with a reserved name is written as `field_<name>` (E07).
- A call with a level below `info` writes nothing (L02).

## Permissions and access control

- The capability has no user roles and no operator settings in this release.
- The application controls the start step. A package must not call it (ST04).
- The output is the standard output of the process. Access to it follows the access to the process. This specification adds no access rule.

## Failure behavior and edge cases

| ID | Condition | Behavior |
| --- | --- | --- |
| F01 | A write to the output fails, for example a closed stream, a broken pipe, or a full disk behind a redirect. | The code that writes the event continues. No error reaches the consumer. At the first failure of an output in a run of the process, the capability writes one report line on standard error in the form `ELIMS logging: output "<name>" failed (<error type>). Events for this output can be missing.` A later failure of the same output in the same run gives no report, also after a recovery (F02) [OQ11]. The name of the output in this release is `stdout`. W4 applies. If standard error also fails, no report is written. |
| F02 | A later write to a failed output succeeds. | The output works again. The capability writes no report. |
| F03 | The output does not accept data, for example a full pipe that nobody reads. | The code that writes the event must not wait. Events wait in the queue (O02). Events are lost while the output does not accept data. |
| F04 | The queue is full. | The capability drops the new event. The code that writes the event continues and does not wait. The capability writes one line on standard error, once for each run of the process: `ELIMS logging: events were dropped because the output queue is full.` |
| F05 | One output fails or does not accept data while another output works. | The failure must not stop, hold, or change the events of the other output. In this release, only one output exists. The rule is part of the pipeline and a test output proves it (AC20) [AQ5]. |
| F06 | A value has no text form, or an event cannot be written in the form E01. | E09. The event is still written, and no error reaches the caller. |
| F07 | The process ends abnormally. | Events in the queue are lost. This is a known limit. Log events are not audit records. |
| F08 | An exception that no code handles. | This specification gives no rule. Sibling outcome C defines it for the backend. |
| F09 | The start step is called in a process where standard output is already closed. | F01 applies on the first write. |

## Data and migration impact

- No database schema change and no Alembic migration.
- `elims-utils` can get a runtime dependency. The architecture stage decides (AQ1, AQ2). If it does, the packages that use `elims-utils` receive it. The package range of each consumer must stay compatible (`elims-com` uses `elims-utils>=1.0,<2`).
- No existing log data moves. No consumer changes in this release (AD01, AD03). The backend keeps its own logging code until sibling outcome C.
- The repository gets one new automatic check (K01).
- In `uv.lock`, only the `elims-utils` entry changes: its dependencies get the underlying library. No locked package is added when the library is structlog, because the backend already locks it (SPEC-003 assessment).

## Security and privacy

- This capability does not protect sensitive data. Sibling outcome B adds protection. For this reason, AD01 stops consumers from adopting it before B is approved.
- Until B, a caller can write a credential, a token, or personal data in a field or in a message, and it reaches the output as written. The documentation must state this limit.
- Exception messages, source lines, and local values never reach the output (E10). This keeps the rule that the backend has today (PRD-002 background).
- The traceback shows file names, line numbers, and function names. These can show the layout of the code. This is accepted for the backend today.
- The reports on standard error contain the name of the output and the error type only. They contain no event data.
- Residual risk: events of third-party libraries through the standard logging module, with their messages and extra fields, reach the output as written until B.
- Residual risk: events in the queue are lost when the queue is full, when the process ends abnormally, and after the exit wait of 5 seconds (O02, O03, F07).
- Residual risk: an output that fails a second time in one run gives no second report (F01). The operator learns of the first failure only.
- Known limit: a logger that does not propagate to the root logger writes outside the pipeline, in its own form (ST09).
- Known limit: the repository check finds import statements and does not find dynamic imports (K01c).

## User-visible behavior and accessibility

- Each event is one line of JSON that a person or a tool can read. The level is text in each event (E03).
- The capability has no terminal color and no screen. Sibling outcome A2 defines terminal output, color, and `NO_COLOR`.
- Reports on standard error are one line each and name the failed output (F01, F04).

## Compatibility and operational constraints

- `utc_now` stays unchanged (K02). The capability is a minor-version addition to `elims-utils` (K03b).
- `elims_utils` does not depend on a web framework (K04).
- The backend keeps its current logging code and its current JSON keys in this release (AD01, AD03).
- The output of the pipeline is standard output as one JSON object on each line. A container runtime that collects standard output, for example Docker with the `json-file` driver, collects it with no change.
- Python 3.13 applies. The rules for threads (X04) were checked on Python 3.13.3, on its free-threaded build, and on Python 3.14.2, which CI also runs (see Assumption lifecycle).
- An application that has its own handlers on the root logger loses them at the start step (ST08). Handlers on other loggers stay.
- `uv.lock` must be generated with the uv version that the project requires (0.13.7). An older uv, for example 0.6.14, writes an older lock format and changes the whole file, which AD02 does not allow.
- On Windows, a redirected standard output uses the locale encoding, for example `cp1252`. E01 makes the pipeline independent of it.
- This specification adds no operator setting and no Docker stack change.

## Acceptance criteria

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC01 | R01, R02 | A test package that imports only `elims_utils`, in a process where the start step ran. | The package writes an `info` event `item_added` with the field `count` equal to 2. | Standard output has one JSON event with `level` `info`, `event` `item_added`, `component` equal to the package import name, and `count` 2. The package source has no import of the underlying library. |
| AC02 | R01, R12 | The built wheels of `elims-utils` and of each package that depends on it. | `scripts/check_wheels.py` installs the wheels together. | The check passes. The packages that use `elims-utils` keep working with the new release. |
| AC03 | R03 | A process where the start step ran. | An ELIMS package writes one event, a standard logging logger `thirdparty` writes one event, and code writes one event inside a scope with a context field. | The three events are in the same output, in the form E01, and the third event carries the context field. |
| AC04 | R04 | A host script that sets a handler and the level `warning` on the root logger of the standard logging module. It does not call the start step. | The script imports each ELIMS package, and a package writes a `warning` event with the field `k` equal to 1. | The handlers and levels of the standard logging module are unchanged by the import. The host handler receives the event with logger name equal to the component and `k` equal to 1. The capability adds no handler. |
| AC05 | R05 | A process where the start step ran. | A standard logging logger `thirdparty` writes `warning("x %s", "y")` with the extra field `ref` equal to `a`. | Exactly one JSON event has `level` `warning`, `component` `thirdparty`, `event` `x y`, and `ref` `a`. |
| AC06 | R05 | The same process. | Standard logging writes one event each at the level numbers 5, 15, 19, 20, 25, 35, 45, 50, and 60. | The numbers 5, 15, and 19 write no event. The others write the levels `info`, `info`, `warning`, `error`, `critical`, and `critical`. |
| AC07 | R06 | A process with no setting, where the start step ran. | Code writes an `info` event. | The event is one JSON line on standard output. Standard error has no event. |
| AC08 | R03 | A process where the start step ran. | The start step is called a second time, then code writes one event with the package and one with the standard logging module. | Each event appears exactly once. |
| AC09 | R07 | All test outputs of this specification. | Each JSON event is read. | Each has `timestamp` in the form E02, `level` from L01, `event`, and a `component` that is not empty. |
| AC10 | R07 | A process where the start step ran and a scope with the context field `user_ref` equal to `a`. | Code writes an event with the named fields `level` equal to `x` and `user_ref` equal to `b`. | The event has `level` from L01, `field_level` `x`, and `user_ref` `b`. |
| AC11 | R07 | A process where the start step ran. | Code writes a field with a value that is a path object, a set, a date, and an object whose text form raises an error. | The path, set, and date appear as their text form. The last field is `<unrepresentable>`. The event is written and no error reaches the caller. |
| AC12 | R07 | A package that writes an `error` event with an exception whose message is `tok-123456` and whose chain has two exceptions. | The event is written. | The event has `error_type` and a `traceback` array with two items with frames only. No output contains `tok-123456`, the message text, or a source line. |
| AC13 | R08 | A scope with the context field `order_ref`. | A package, the standard logging module, and a nested call each write an event in the scope, and one more event is written after the scope. | The three events in the scope carry `order_ref`. The event after the scope does not. |
| AC14 | R08 | An outer scope with `a` 1 and an inner scope with `a` 2 and `b` 3. | Code writes in the inner scope, then in the outer scope after the inner scope ends. | The first event has `a` 2 and `b` 3. The second has `a` 1 and no `b`. |
| AC15 | R08 | A scope with the context field `job_ref`. | The code writes an event from a task that `asyncio.create_task` starts, from work that `asyncio.to_thread` runs, from a thread that `threading.Thread` starts, and from work that `loop.run_in_executor` runs. | The first two events carry `job_ref`. The last two do not. |
| AC16 | R09, Q03 | 50 asynchronous tasks and 20 threads, each opens its own scope with its own `scope_ref` and runs at the same time. | Each writes events through a package and through the standard logging module. | Each event carries the `scope_ref` of its own scope only. |
| AC17 | R10, Q04 | A process where the start step ran and a test that makes each write to standard output fail. | Code writes 100 events. | The code completes. No error reaches it. |
| AC18 | R10, Q04 | A process where standard output is a pipe that nobody reads. | Code writes 100 events. | The code completes before the pipe is read. It does not wait for the output. |
| AC19 | R11, Q04 | The case of AC17. | 10 writes fail. Then the failure stops and a new event is written. | Standard error has exactly one report line in the form F01. The new event is written and no new report appears. |
| AC20 | R11 | The pipeline with a second test output that works [AQ5]. | The first output fails. Code writes 100 events. | The second output has all 100 events. The code completes. |
| AC21 | R10, Q04 | An output that does not accept data, and the documented queue size. | Code writes more events than the queue size. | The code completes without waiting. Some events are dropped. Standard error has exactly one line in the form F04. |
| AC22 | R10 | A slow output that works. A second run uses an output that never accepts data. | Code writes 100 events, and the process ends normally. | In the first run, all 100 events are in the output before the process exits. In the second run, the process exits within 5 seconds of the end of its work, plus a test tolerance of 1 second. |
| AC23 | R12 | `elims-utils` after the change. | The existing tests of `utc_now` run. | They pass, and `utc_now` imports from `elims_utils` as before. |
| AC24 | R01, R12 | The change, and the release pull request of Release Please that includes it. | A reviewer reads the commit type, `packages/elims-utils/docs/changelog.md`, the exports of `elims_utils`, and the calculated version. | The commit type is `feat`. The changelog has an "Unreleased" entry for the capability. The public API of the capability is exported from `elims_utils`. The calculated version is a minor increase. |
| AC25 | R02, Q02 | Python files that import the underlying library: one in `backend/app`, one in `backend/tests`, one in the tests of another package, one in `packages/elims-utils/src`, and one in `packages/elims-utils/tests`. | The repository check runs. | The check fails for the first three files and names each file and line. It passes for the two files in `packages/elims-utils`. The entry `backend/app/logging.py` passes, and its line in the check configuration has the comment of K01b. |
| AC26 | Q01 | The test report. | A reviewer maps tests to requirements. | Each `Must` requirement of PRD-002 has at least one automated test, and coverage is at least 80%. |
| AC27 | Q05 | The documentation. | A reviewer reads it. | It contains each item of K06 and the limit about sensitive data in "Security and privacy". |
| AC28 | Q06 | `elims-utils` alone. | Its build, tests, and strict type checks run. | All pass. |
| AC29 | AD02, AD03 | The change that implements this specification. | A reviewer lists the changed files and reads the diff of `uv.lock`, of the root `pyproject.toml`, and of the root `mkdocs.yml`. | Each changed file is in a path that AD02 allows. In `uv.lock`, only the `elims-utils` entry changed. In the root `pyproject.toml`, only the lint configuration changed. In `mkdocs.yml`, only the `elims-utils` navigation entries changed. No path of AD03 changed, and no version field changed. |
| AC30 | R07 | A process where the start step ran, a package with the import name `elims_example`, the root logger, and standard logging loggers `uvicorn.error` and `alembic.runtime` that have no handler of their own and propagate. Uvicorn and Alembic do not configure them in this test. | Each writes one event. | The components are `elims_example`, `uvicorn`, `alembic`, and `root`. |
| AC31 | R04 | A process with a host configuration of the standard logging module. | Each ELIMS package is imported, and no start step is called. | The handlers, the levels, the propagation, and the disabled state of all loggers are the same before and after the imports. |
| AC32 | R01 | An environment with `elims-utils` and no web framework. | Code imports `elims_utils`, calls the start step, and writes an event. | The import and the event succeed. The package metadata lists no web framework. |
| AC33 | R03, R05 | A process where the root logger has a host handler and the level `warning`, and a logger `other` has its own handler, the level `error`, and propagation on. | The application calls the start step. Then a logger `thirdparty` writes an `info` event. | The root logger has the pipeline as its only handler and the level `info`. The `info` event appears exactly once in standard output. The host handler receives no event after the start step. The handler, the level, and the propagation of `other` are unchanged. |
| AC34 | R05 | A process where a logger `isolated` has its own handler and propagation off, and a logger `dual` has its own handler and propagation on. The start step ran. | Each logger writes one `warning` event. | Standard output has no event from `isolated`. Its own handler receives the event, and its propagation is still off. Standard output has exactly one pipeline event from `dual`, and the own handler of `dual` also receives the event. |
| AC35 | R11, Q04 | The case of AC17. | Writes fail, then writes succeed, then writes fail again, in one run of the process. | Standard error has exactly one report line in the form F01 for the run. |
| AC36 | R07, R10 | A process where the start step ran and standard output is a stream with the encoding `cp1252`, for example a redirect on Windows or `PYTHONIOENCODING=cp1252`. | Code writes an event with a field value that contains `café ✓`. | The output has the event as one line of valid UTF-8 that contains `café ✓`. Standard error has no report. No error reaches the caller. |

## Verification plan

- **Wheel check.** AC02 runs `scripts/check_wheels.py`, which the repository already has.
- **Unit tests in `elims-utils`.** AC01, AC03 to AC23, and AC30 to AC36 run in the package tests. AC36 runs on Linux in CI with `PYTHONIOENCODING=cp1252`. Tests capture standard output and standard error. AC33 and AC34 restore the standard logging module after each test. AC15 runs on Python 3.13 and in the Python 3.14 CI job.
- **Test output.** AC20 needs a second output. The architecture stage defines how a test adds one without a public API (AQ5).
- **Blocked output.** AC18, AC21, and AC22 use a real pipe or a test stream that blocks. They do not use a fake that returns at once.
- **Repository check.** AC25 runs in CI on each pull request, in a job that the architecture stage selects (AQ6).
- **Change review.** AC24, AC27, and AC29 are reviews against the diff of the change. AC24 also reads the release pull request of Release Please.
- **Documentation.** The strict MkDocs build for `elims-utils` and for the repository must pass.
- **Commands.** The required Python checks from `CLAUDE.md` apply: ruff check, ruff format check, mypy, and `pytest --cov`. `docs/operations/command-reference.md` and GitHub Actions are the authority.
- **Traceability.** Each test must name its acceptance criterion and its PRD requirement.
- **Language.** The language of this specification is STE-assisted. It is not certified ASD-STE100.

## Architecture questions

These choices need `/architecture-shaper`. This specification does not decide them. ADR-005 and ADR-006 were accepted for the earlier, larger PRD. They must be reassessed against this specification before use.

- AQ1. Which underlying logging library? The owner prefers structlog and does not want two libraries mixed (PRD-002 Q14). ADR-005 chose structlog for the earlier scope.
- AQ2. Can `elims-utils` take a runtime dependency on that library and stay inside its package boundary (PRD-002 Q13)? ADR-005 chose a required dependency for the earlier scope.
- AQ3. How does the capability connect the standard logging module (ST03, ST05) without a change of a host configuration at import (ST02), and with a change of the root logger only at the start step (ST08, ST09)?
- AQ4. How is `component` found with no action by the caller (E05)?
- AQ5. How does the output avoid making the caller wait (O02, F03), how are failures detected and reported once (F01), and how can a test add a second output (F05, AC20) without a public API?
- AQ6. How does the repository check K01 work, which CI job runs it, and how is the allow-list entry kept visible and removed by sibling outcome C?
- AQ7. How do scopes isolate between tasks and threads (X04, X05)?
- AQ8. How large is the queue (O02)?

## Dependencies

- PRD-002, approved on 2026-11-28 (revision for outcome A1).
- The underlying logging library (AQ1).
- `packages/elims-utils`, including its versioning and changelog rules.
- Sibling outcome B, as an adoption precondition (AD01). It is not a dependency of the behavior in this specification.
- SPEC-002 as a reference for the sibling outcomes. It is not a dependency.

## Assumption lifecycle

| State | Claim | Owner | Verification or mitigation | Resolution gate or reassessment | Consequence if false |
| --- | --- | --- | --- | --- | --- |
| Verified | On Python 3.13.3, a task from `asyncio.create_task` and work from `asyncio.to_thread` receive the context of the caller. A thread from `threading.Thread` and work from `loop.run_in_executor` start with an empty context. | Fabien Meyer | Run on 2026-11-28 with a short script on Python 3.13.3. The script printed `{'Thread': 'EMPTY', 'to_thread': 'scope', 'create_task': 'scope', 'run_in_executor': 'EMPTY'}`. The same script gave the same result on 2026-11-28 on Python 3.14.2 and on the free-threaded Python 3.13.3 build (SPEC-003 assessment). AC15 checks the same on each run of the tests. | Closed. Reassess when the Python version changes. | X04 would not match the platform, and AC15 would fail. |
| Verified | The root logger has the level `warning` by default. A record of a logger with propagation off does not reach the root handlers. A record of a logger with its own handler and propagation on reaches its own handler and the root handlers. The default configuration of Uvicorn gives the loggers `uvicorn` and `uvicorn.access` their own handlers with propagation off. | Fabien Meyer | Run on 2026-11-29 in the repository environment: `uvicorn.config.LOGGING_CONFIG` and a test of the standard logging module. AC33 and AC34 check the behavior of the standard logging module on each run of the tests. | Closed. Reassess when Uvicorn or Python changes its logging defaults. | ST08 and ST09 would not match the platform, and AC33 or AC34 would fail. |
| Verified | On this Windows host, Python 3.13 uses `cp1252` for a redirected standard output, and a print of `✓` raises `UnicodeEncodeError`. | Fabien Meyer | Run on 2026-11-29 in the repository environment. AC36 checks E01 on each run of the tests. | Closed. Reassess when Python changes its default encoding for redirected streams. | E01 would not be necessary, but it does no harm. |
| Verified | With structlog added to `elims-utils`, `uv lock` changes only the `elims-utils` entry of `uv.lock` (`dependencies` and `requires-dist`), and adds no package. The ruff ban of the library works when its per-file ignores are in the root `pyproject.toml`. A per-file ignore table in `packages/elims-utils/pyproject.toml` replaces the root table for that package, so the `S101` ignore for its tests stops working. | Fabien Meyer | Run on 2026-11-29 in scratch copies of the repository configuration, compared by content. The scratch copies are deleted. AC25 and AC29 check the real change. | Closed. Reassess when uv or ruff changes its configuration rules. | AD02 would allow the wrong paths, and AC29 would fail. |
| [ACCEPTED-RISK] | Consumers adopt the capability only after sibling outcome B is approved, and a person enforces this rule. | Fabien Meyer | Rules AD01 to AD03 and AC29 check that this change touches no consumer. They cannot stop a later change. Reassess when sibling outcome B is approved or when the first consumer adopts. | Decision of 2026-11-28 (PRD-002 constraint). Reassess at the approval of sibling outcome B. | A consumer can log sensitive data without protection. |

## Open questions

The owner answered four questions on 2026-11-28 (OQ1, OQ2, OQ7, OQ9 below). The other items were proposals, or earlier owner decisions for SPEC-002 that this specification carries over. Each one is a behavior that PRD-002 does not fix. The owner approved all of them, OQ1 to OQ9, with version 1 of this specification on 2026-11-28. This includes the proposed key names in OQ2. OQ10 and OQ11 are new in version 2. They are owner answers of 2026-11-29 to the blocking findings B1 and B2 of the product review. The owner approved them with version 2 on 2026-11-29. OQ12 to OQ14 are new in version 3. They are owner answers of 2026-11-29 to the second product review. The owner approved them with version 3 on 2026-11-29. No question is open.

- OQ1. **Owner answer.** Before the start step, ELIMS packages give their events to the standard logging module and change nothing in it (ST03, AC04). This carries over SPEC-002 OQ1.
- OQ2. **Owner answer.** An exception gives `error_type` and frames only. The message, the source lines, and the local values are never written (E10, AC12). This carries over SPEC-002 OQ6. The key names `type`, `frames`, `file`, `line`, and `function` are proposals.
- OQ3. **Carried over, owner approved for SPEC-002.** Tasks that `asyncio.create_task` starts and work that `asyncio.to_thread` runs get the context. Threads that code starts itself and `run_in_executor` do not (X04, AC15). This replaces SPEC-002 X04, which also named the worker threads of the backend framework. That part belongs to sibling outcome C.
- OQ4. **Carried over, owner approved for SPEC-002.** A field with a reserved name is written as `field_<name>`. A named field wins over a context field of the same name (E07, E08, AC10). The timestamp form, the level names, the standard level mapping, and the component rules of E02, E03, E05, and L03 are also carried over.
- OQ5. **Proposal.** A second call of the start step has no effect (ST06, AC08). SPEC-002 C04 replaced the first configuration, but this release has no setting to replace.
- OQ6. **Proposal.** A value without a text form is written as `<unrepresentable>`, and the event is still written (E09, AC11). Sibling outcome B can replace this with its marker.
- OQ7. **Owner answer.** The minimum level is fixed at `info` and the output is fixed at standard output until sibling outcome A2 (ST07, L02, O01, AC07). This follows PRD-002-R06 and replaces SPEC-002 OQ2 and OQ3.
- OQ8. **Carried over, owner approved for SPEC-002.** Events wait in a limited queue. When it is full, the capability drops the new event and reports it once. At normal exit it writes the queued events and waits at most 5 seconds (O02, O03, F04, AC21, AC22). The size is an architecture choice (AQ8). This carries over SPEC-002 OQ22.
- OQ9. **Owner answer.** The repository check ships in this release with one visible allow-list entry, `backend/app/logging.py`, until sibling outcome C (K01b, AC25).
- OQ10. **Owner answer, 2026-11-29.** The start step changes the root logger only: it replaces its handlers with the pipeline and sets its level to `info`. It changes no other logger. The bridge covers root-reaching records only. Loggers that do not propagate, for example the default loggers of Uvicorn, stay outside the pipeline until sibling outcome C (ST05, ST08, ST09, AC30, AC33, AC34). This answers product review finding B1.
- OQ11. **Owner answer, 2026-11-29.** Each output reports a failure once in each run of the process. A recovery gives no report, and a later failure after a recovery gives no new report (F01, W4, AC19, AC35). This answers product review finding B2.
- OQ12. **Owner answer, 2026-11-29.** The change may touch `packages/elims-utils/`, the `elims-utils` entry of `uv.lock`, the lint configuration of the root `pyproject.toml`, the `elims-utils` navigation entries of the root `mkdocs.yml`, and the documents of this release. It must not touch the backend, other packages, the CI workflows, the release files, or a version (AD02, AD03, K03b, AC29). This answers finding B1 of the second product review.
- OQ13. **Owner answer, 2026-11-29.** The pipeline writes UTF-8 bytes whatever the encoding of the stream (E01, AC36). This answers finding N7 of the second product review.
- OQ14. **Owner answer, 2026-11-29.** The tests of `elims-utils` may import the underlying library, because the package owns it. All other tests stay inside the check (K01, AC25). This answers finding N8 of the second product review.

## Approval

Fabien Meyer approved version 3 of this specification on 2026-11-29 with the explicit statement "I approve SPEC-003". The approval covers OQ1 to OQ14 and the items in "Assumption lifecycle". The approval does not authorize implementation.

- **Version 1, 2026-11-28.** Fabien Meyer approved it with the statement "I approve SPEC-003". The approval covered OQ1 to OQ9 and the items in "Assumption lifecycle".
- **Revision, 2026-11-29 (version 2).** The product review of 2026-11-28 returned the verdict `revise-specification` with two blocking findings. B1: ST05 promised that every event of the standard logging module reaches the output, but the start step did not define what it may change, and loggers that do not propagate cannot reach the root handler. B2: F01 limited the report to once in each run, but W4 implied a new report after each recovery. The revision changes ST05, F01, W4, W1, K06, AC30, and AQ3. It adds ST08, ST09, AC33 to AC35, OQ10, OQ11, the terms "Run of the process" and "Root-reaching record", and one verified item in "Assumption lifecycle". It also extends the evidence for X04 to Python 3.14.2. This reopened the approval.
- **Version 2, 2026-11-29.** Fabien Meyer approved the revised specification with the statement "I approve SPEC-003". The approval covered OQ1 to OQ11.
- **Revision, 2026-11-29 (version 3).** The second product review returned `revise-specification` with one blocking finding. B1: AD01 and AC29 did not allow the `uv.lock` and root `pyproject.toml` changes that the required dependency and the check make necessary. The revision splits AD01 into AD01 to AD03 and rewrites AC29. It splits K01 and K03 into atomic rules (K01a to K01c, K03a, K03b) and rewrites AC24 and AC25. It also applies the optional findings N2 (`related_decisions`), N6 (O03), N7 (E01, AC36), and N8 (K01). It adds OQ12 to OQ14, two verified items in "Assumption lifecycle", and two compatibility notes. This reopened the approval.
- **Version 3, 2026-11-29.** Fabien Meyer approved the revised specification with the statement "I approve SPEC-003".

**Final product-package approval, 2026-11-29.** Fabien Meyer gave final approval to the complete product package with the explicit statement "I give final approval to the PRD-002 product package". The package is PRD-002, this specification (version 3), and `docs/decisions/assessments/SPEC-003-assessment.md` (version 3). The approval followed the third product review of 2026-11-29, which returned `pass` with no blocking finding. The approval does not authorize implementation. The next stage is `/04-delivery-planning-issue-shaper` with the three package paths.

SPEC-002, ADR-005, and ADR-006 were written for the earlier PRD-002. They stay unchanged. ADR-005 and ADR-006 must be reassessed against this specification and the sibling specifications before reuse. The decision about the status of SPEC-002 (for example, a move to `superseded/`) belongs to the owner and is not made here.

## Implementation evidence

None. No implementation exists.

```yaml
context-report:
  input-files: 3
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 50414
  estimated-output-tokens: 12604
  exact-context-used: unavailable
```
