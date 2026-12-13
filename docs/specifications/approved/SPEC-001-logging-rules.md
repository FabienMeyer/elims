---
id: SPEC-001
title: Shared logging rules for ELIMS components
status: approved
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-07
approved_by: Fabien Meyer
approved_at: 2026-12-07
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_prd: PRD-001
related_decisions: [ADR-001]
related_change_brief: docs/product/changes/CHANGE-001/brief.md
policy_version: 1.5.0
workflow_profile: critical
---

## Summary

This specification defines the observable behavior for PRD-001. It contains:

- the logging rules (LR-01 to LR-18e) that the ELIMS logging rules document
  must publish;
- the correlation behavior between the frontend and the backend;
- the behavior of the automated logging check.

In this delivery, all log output of the backend goes through the shared host
pipeline of ADR-001. The backend's own events (`http_request`,
`request_failed`) and its third-party records (LR-17) then contain
`timestamp`, `level`, `component`, `event`, and `correlation_id`. This overlaps
with the sibling PRD "Safe, structured production logs". The owner accepted the
overlap on 2026-12-06. That sibling PRD keeps the remaining conformance work:
the conformance of later backend and CLI events, and the change of LR-02 to
LR-05 from report-only to blocking.

## Terms and representations

| Domain term | Meaning | Model, API, or UI representation | Boundary example |
| --- | --- | --- | --- |
| Log event | One record that an ELIMS component, or a third-party library inside an ELIMS process, writes to describe what it does. | In production: one JSON object on one line. | A command result that the CLI prints on standard output is not a log event. |
| Third-party record | A log event that a third-party library writes inside an ELIMS process, for example uvicorn, Alembic, or SQLAlchemy. | A log event with the host process in `component` and the library logger name in `logger`. | A MariaDB server log is not a third-party record, because MariaDB is a separate service. |
| ELIMS component | Code in `frontend/`, `backend/`, or `packages/` that is tracked in this repository. | The `component` field. Its value is the distribution name, for example `elims-backend`. | An untracked local folder under `packages/` is not an ELIMS component. |
| ELIMS process | An ELIMS component that runs as an operating-system process: the backend or the CLI. | Process standard output and standard error. | A package such as `elims-com` is not a process. Its events go to the stream of the process that loads it. |
| Event name | A stable identifier for the type of a log event. | The `event` field. | `http_request` is an event name. `request to /api/health` is not, because it contains a variable value. |
| Log level | The severity of a log event, from a fixed set. | The `level` field. | `warn` is not a valid level. `warning` is valid. |
| Frontend action | One user interaction or one automatic operation in the frontend that can cause one or more backend requests. An automatic retry of a failed request belongs to the same frontend action. | Not represented in the UI. | An automatic refetch of the health status is one frontend action of its own. |
| Correlation identifier | A random value that all log events caused by one frontend action share. | The `correlation_id` field in log events. The `X-Correlation-ID` HTTP request and response header. | A health probe without the header still gets a correlation identifier. No frontend event shares it. |
| Credential | A secret that gives access. | See LR-07. | A database URL without a password is not a credential. |
| Personal data | Data that identifies a natural person directly or indirectly. | See LR-08. | A pseudonymous user identifier is personal data. |
| Laboratory data | Measurement, sample, result, and instrument data. | Named fields of a log event. | An operator name inside a measurement record is personal data, not laboratory data. |
| Logging check | The automated check that PR-12 requires. It has a static part and a runtime part. | CI jobs that the `ci-ok` aggregate job needs. The `main` ruleset must require `ci-ok`. | Code review is not part of the logging check. |
| Error event | A log event that records an exception, at any level. | LR-11a requires the `error_type` field. | A `warning` event for an invalid header is not an error event, because no exception occurs. |
| Failure event | The error event that an ELIMS process writes when it stops because of an uncaught exception, a startup failure, or a migration failure. | A log event with `event` set to `process_failed` and `level` set to `critical`. | The message for an unknown CLI option is command output, not a failure event. |
| Host pipeline | The shared logging setup through which an ELIMS process writes its log events. | Not visible. ADR-001 defines it. | A package has no host pipeline. It uses the one of the process that loads it. |
| Check exception | A marked log call for which the logging check does not report report-only findings. It has a written reason. | A marker beside the log call in the source code. | A marker that names a blocking rule (LR-07 to LR-11d) is not a valid check exception. A marker without a reason is not valid. |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PR-01 | Business rules: rules document | AC-01, AC-02 |
| PR-02 | Business rules: LR-02 to LR-05; Inputs, outputs, and validation | AC-03, AC-04, AC-05, AC-27 |
| PR-03 | Business rules: LR-03 | AC-04 |
| PR-04 | Business rules: LR-06 | AC-06 |
| PR-05 | Business rules: LR-07; Security and privacy | AC-07, AC-08 |
| PR-06 | Business rules: LR-08, LR-09; Security and privacy | AC-07, AC-09, AC-10, AC-24 |
| PR-07 | Business rules: LR-10, LR-11a to LR-11d, LR-17a | AC-07, AC-11, AC-12, AC-35 |
| PR-08 | Workflows: correlation; Business rules: LR-12, LR-13; Inputs, outputs, and validation | AC-13, AC-14, AC-15, AC-16, AC-28, AC-29, AC-32, AC-34 |
| PR-09 | Business rules: LR-14, LR-17, LR-18 to LR-18d; Workflows: process failure | AC-17, AC-18, AC-25, AC-30, AC-35, AC-36, AC-37, AC-38 |
| PR-10 | Business rules: LR-15, LR-17 | AC-17, AC-25, AC-35, AC-36 |
| PR-11 | Business rules: LR-16; Compatibility | AC-19, AC-30, AC-37 |
| PR-12 | Workflows: logging check; Failure behavior; Dependencies | AC-05, AC-07, AC-20, AC-21, AC-22, AC-23, AC-26, AC-31, AC-33 |

| Quality expectation | Specification section | Acceptance criteria |
| --- | --- | --- |
| QE-01 | Verification plan: reference sets | AC-07 |
| QE-02 | Verification plan: reference sets | AC-24 |
| QE-03 | Workflows: logging check | AC-21 |
| QE-04 | Business rules: LR-14, LR-18a, LR-18b | AC-18, AC-30, AC-35, AC-36, AC-37 |
| QE-05 | Workflows: correlation | AC-15, AC-34 |
| QE-06 | Business rules: rules document | AC-02 |
| QE-07 | Business rules: rules document | AC-01 |

## Workflows and state transitions

### Correlation from the frontend to the backend

1. A frontend action starts. The frontend creates one new correlation
   identifier for the action.
2. The frontend sends the correlation identifier in the `X-Correlation-ID`
   header of each backend request that the action causes. An automatic retry
   sends the same correlation identifier as the request that failed.
3. The backend validates the header value (see Inputs, outputs, and
   validation).
   - If the value is valid, the backend uses it.
   - If the header is missing, the backend creates a new correlation
     identifier.
   - If the value is not valid, the backend creates a new correlation
     identifier and writes one `invalid_correlation_id` event at level
     `warning`. This event does not contain the received value.
4. Each backend log event for the request contains the correlation
   identifier in the `correlation_id` field.
5. The backend returns the correlation identifier in the `X-Correlation-ID`
   response header. This includes error responses.
6. When the frontend writes log events for the action, each event contains
   the same `correlation_id`. The frontend-diagnostics PRD defines where
   frontend events go.

### Process failure

This workflow applies when an ELIMS process stops because of an uncaught
exception, a startup failure, or a migration failure. It applies unless
`ENVIRONMENT` is `development` or `test`. A missing or invalid `ENVIRONMENT`
value thus has the same effect as `production`.

The backend and the migrations read `ENVIRONMENT` from the same sources as the
backend settings: the environment variable, then the `.env` file. This is also
true when another setting is invalid. The CLI reads only the environment
variable.

1. The process writes one failure event on its log stream: standard output
   for the backend and the `migrate` container, standard error for the CLI.
2. The process writes no traceback, exception message, or other text about
   the failure. Third-party records about the failure are log events that
   obey LR-17 and LR-17a.
3. The process stops with a non-zero exit status.

In `development` and `test`, the process shows the cause of the failure to the
developer instead (LR-18e). A traceback that Python prints when a process stops
is not a log event, and this specification does not restrict it.

A developer can also run the `uvicorn` or `alembic` command directly. The text
that such a command writes before ELIMS code configures the log output, or from
the uvicorn reload process, is not a log event.

This workflow starts when the first ELIMS code of the process runs. It does
not apply when the operating system kills the process, when the Python
interpreter crashes, or when Python cannot load the first ELIMS code.

### Logging check

The logging check runs on each pull request before merge. It has two parts.
The runtime part runs inside the existing root pytest session of the CI
`test` job, so the tests run once. The static part runs in its own CI job.
`ci-ok` needs both jobs.

- **Static part:** it reads the source code of each ELIMS component that
  writes log events. It reports log calls whose field names match a
  forbidden field name (LR-07 to LR-11d).
- **Runtime part:** it inspects the log events that the automated test
  suites cause. It reports forbidden values (LR-07 to LR-11d) and missing or
  invalid required fields (LR-02 to LR-05).

The logging check has two finding classes:

| Finding class | Rules | Effect on the pull request |
| --- | --- | --- |
| Blocking | LR-07 to LR-11d, and invalid check-exception markers | The check fails and `ci-ok` fails. Because the `main` ruleset requires `ci-ok`, the pull request cannot be merged. |
| Report-only | LR-02 to LR-05 | The check reports the finding and passes. |

The report-only class stays in effect until the delivery of the sibling PRD
"Safe, structured production logs" changes LR-02 to LR-05 to blocking. That
change is a reviewed change to this behavior. The check does not change the
class by itself.

A false blocking finding is not suppressed with a check exception. It is
corrected with a reviewed change to the permitted field names or patterns of
the logging check, together with a new item in the permitted reference set.

## Business rules

### Rules document

- The ELIMS documentation must contain one logging rules document. It must
  contain all the logging rules in the table below.
- Each rule in the document must have its identifier and at least one
  example.
- The documentation index must link to the logging rules document.
- The document must use STE-assisted language.

### Logging rules

| ID | Rule |
| --- | --- |
| LR-01 | The logging rules apply to each ELIMS component in all environments: `development`, `test`, and `production`. |
| LR-02 | Each log event must contain the fields `timestamp`, `level`, `component`, and `event`. |
| LR-03 | The `level` value must be one of `debug`, `info`, `warning`, `error`, or `critical`. Each level has this meaning: `debug` gives detailed diagnostic data for developers. `info` records a normal, significant step. `warning` records an unexpected condition, and the operation continues. `error` records an operation that failed. `critical` records a condition that stops the component from doing its work. |
| LR-04 | The `timestamp` value must be an ISO 8601 date and time in UTC. |
| LR-05 | The `component` value must be the distribution name of the component: `elims-frontend`, `elims-backend`, `elims-cli`, `elims-com`, `elims-database`, `elims-instruments`, `elims-utils`, or the distribution name of a later package. A package that a process loads uses its own name, not the name of the process. |
| LR-06 | The `event` value should be a stable `snake_case` name without variable values. A log event should keep variable values in named fields. |
| LR-07 | A log event must not contain a credential. Credentials are passwords, access tokens, refresh tokens, API keys, private keys, session cookies, `Authorization` header values, `Cookie` header values, and connection strings that contain a password. |
| LR-08 | A log event must not contain personal data. Personal data includes names of persons, email addresses, pseudonymous user identifiers, and client IP addresses. The IP address of a server, a service, a bind address, or an instrument is not personal data. |
| LR-08a | The logging check treats an IP address value as a client IP address, except in three cases: the field name starts with `instrument_` or `server_`, or the value is an unspecified address (`0.0.0.0`, `::`), or the value is a loopback address (`127.0.0.0/8`, `::1`). |
| LR-09 | When a value is both laboratory data and personal data, LR-08 applies. |
| LR-10 | A log event must not contain a raw request body, a raw response body, or a full query string. |
| LR-11a | An error event must contain the error type in the `error_type` field. |
| LR-11b | An error event may contain stack frames. |
| LR-11c | A stack frame must contain only the module name or the file path relative to the component, the function name, and the line number. |
| LR-11d | An error event must not contain an exception message or the values of local variables. LR-17b gives the only exception. |
| LR-12 | A log event that a frontend action causes must contain the correlation identifier of that action in the `correlation_id` field. |
| LR-13 | The correlation identifier must be a random version 4 UUID. It must not come from a user, session, or device identifier. |
| LR-14 | An ELIMS process in the `production` environment must write each log event as one JSON object on one line. |
| LR-15 | The backend must write its log events to standard output. |
| LR-16 | The CLI must write its log events to standard error. The CLI must not write log events to standard output. |
| LR-17 | An ELIMS process must write each third-party record as a log event that obeys LR-02 to LR-16. The `component` value is the ELIMS process (`elims-backend` or `elims-cli`). The `logger` field contains the name of the library logger, for example `uvicorn.error`. The `event` value is `library_record`, and the `message` field contains the text of the library. |
| LR-17a | Unless `ENVIRONMENT` is `development` or `test`, a third-party record at level `error` or `critical` must not contain the `message` field, because libraries put exception messages in this text. In all environments, the record must contain `error_type` when it has an exception, also when the exception object is the record text. |
| LR-17b | In `development` and `test`, a third-party record at level `error` or `critical` must keep its text in the `message` field. LR-11c and LR-11d do not apply to this text. LR-07 to LR-10 apply to it. The process must replace the path of the user home folder in this text with `~`. |
| LR-18 | When an ELIMS process stops as the process failure workflow describes, it must write exactly one failure event. |
| LR-18a | The failure event must be one JSON object on one line. It must contain `error_type`: the type of the exception that caused the failure, not of the exit that follows it. It must not contain the exception message. |
| LR-18b | The process must not write other text about the failure to standard output or standard error, except third-party records that obey LR-17 and LR-17a. |
| LR-18c | The process must stop with a non-zero exit status. |
| LR-18d | When the validation of the backend settings fails, the failure event must contain the `invalid_settings` field. This field lists the environment variable name of each setting that is missing or invalid. When a validation rule uses more than one setting, the field lists each setting that the operator must correct. The event must not contain the values of settings. |
| LR-18e | In `development` and `test`, a process that stops because of a failure must show the type and the message of the causing exception on standard output or standard error. It must stop with a non-zero exit status. |

## Inputs, outputs, and validation

### `X-Correlation-ID` request header

- **Valid value:** a version 4 UUID with the RFC 9562 variant, in the
  canonical 8-4-4-4-12 hexadecimal format, 36 characters long. The version
  digit is `4`. The variant digit is `8`, `9`, `a`, or `b`. Uppercase and
  lowercase are both valid. The backend uses the lowercase form in log events
  and in the response header.
- **Missing header:** this is normal. The backend creates a new correlation
  identifier and writes no warning.
- **Invalid value:** any other value, an empty value, or more than one
  header. A well-formed UUID of another version, another variant, or the nil
  UUID is invalid. The backend creates a new correlation identifier and writes one
  `invalid_correlation_id` warning event. The event does not contain the
  received value or its length.
- The header has no effect on authorization, routing, or the response body.

### CLI environment

- The CLI reads the `ENVIRONMENT` variable. It uses the same values as the
  backend: `development`, `test`, and `production`.
- If `ENVIRONMENT` is not set, the CLI writes JSON log events, as in
  `production`.
- If `ENVIRONMENT` has another value, the CLI writes JSON log events and one
  `invalid_environment` warning event. The event does not contain the value.
- In `development` and `test`, this specification does not define the
  format. The sibling PRD "Readable development logs for Python components"
  defines it. Until then, JSON is a conforming format in all environments.

### Logging check output

- Each finding contains the rule identifier and the finding class.
- A static finding contains the file path and the line number.
- A runtime finding contains the component, the event name, and the test that
  caused the event.
- A finding must not contain the forbidden value or a part of it.
- The output lists each active check exception with its location and reason.

### Check exceptions

- A developer can mark one log call as a check exception for one or more
  report-only rules (LR-02 to LR-05).
- The marker must contain a written reason. A marker without a reason is a
  blocking finding.
- A marker that names a blocking rule (LR-07 to LR-11d) is a blocking
  finding. The logging check still reports the blocking findings of that log
  call.
- The logging check does not report the named report-only findings for a
  marked log call. This applies to the static part and to the runtime events
  of that call.
- A check exception applies to one log call only.

## Permissions and access control

- This specification adds no endpoint, permission, or role.
- The `X-Correlation-ID` header is accepted on all backend routes. It does not
  give access and does not change access decisions.
- Production business routes stay fail-closed. This specification does not
  change `require_application_access`.

## Failure behavior and edge cases

| Case | Behavior |
| --- | --- |
| A request comes from a client that is not the frontend, for example a health probe or the CLI. | The backend creates a correlation identifier. No frontend event shares it. |
| One frontend action causes more than one backend request. | All requests send the same correlation identifier. |
| The frontend automatically retries a failed request. | The retry is part of the same frontend action. It sends the same correlation identifier. |
| The frontend automatically fetches the same data again after a success or after the last retry. | This is a new frontend action with a new correlation identifier. |
| The database is not reachable when the `migrate` container starts in `production`. | The container writes one failure event with `error_type` and stops with a non-zero exit status. |
| uvicorn logs the traceback of a failed startup as the text of a record. | In `production`, LR-17a applies and the log event does not contain the text. In `development` and `test`, LR-17b applies and the developer sees the traceback. |
| The port of the backend is already in use. | uvicorn logs the exception and exits. In `production`, the failure event contains the `error_type` of that exception, for example `OSError`. In `development` and `test`, the third-party record shows the text. |
| A required backend setting is missing. | The failure event names the setting in `invalid_settings` (LR-18d). |
| In `production`, `DATABASE_URL` is missing, uses SQLite, or contains `change-me`, or `APP_DEBUG` is `true`. | `invalid_settings` lists `DATABASE_URL`, `APP_DEBUG`, or both. It does not list `ENVIRONMENT`, which only selects the rule. The backend applies this rule only when each setting is valid on its own. |
| A `DATABASE_URL` value passes the settings validation but cannot be used, for example because its driver does not exist. | This is not a validation failure. The failure event contains `error_type` and no `invalid_settings`. |
| A user gives the CLI an unknown option. | The usage message is command output. It can be plain text on standard error. LR-14, LR-18, and LR-18e do not apply to it. |
| A frontend request fails or times out before the backend receives it. | No backend event exists for it. The frontend events of the action keep the correlation identifier. |
| The backend fails while it handles a request. | The `request_failed` event and the 500 response contain the correlation identifier. The event contains `error_type`. It does not contain the exception message. |
| A stack frame path is absolute and contains a user home folder. | This breaks LR-08 and LR-11c. Frames must use a module name or a path relative to the component. |
| An instrument resource string contains an IP address, for example `TCPIP0::192.168.1.50::inst0::INSTR`. | Permitted in a field whose name starts with `instrument_`, for example `instrument_resource` (LR-08a). In any other field, the logging check reports an LR-08 finding. |
| uvicorn writes `Uvicorn running on http://0.0.0.0:8000`. | Permitted. `0.0.0.0` is an unspecified bind address, not a client address (LR-08a). |
| A service address that is not unspecified or loopback, for example a database host IP, must be logged. | The field name must start with `server_` (LR-08a). Otherwise the logging check reports an LR-08 finding. A false finding in a third-party record is corrected in the rule catalogue. |
| A client sends a well-formed version 1 UUID in `X-Correlation-ID`. | Invalid. The backend creates a new correlation identifier and writes one `invalid_correlation_id` warning. A version 1 UUID can contain a device address. |
| A person name appears inside free text. | The logging check cannot find all person names by pattern. LR-06 and LR-08 reduce this risk, and the security review checks it. |
| The logging check itself fails to run. | The job fails and `ci-ok` fails. Because the `main` ruleset requires `ci-ok`, the pull request cannot be merged. |
| The logging check finds a credential, and the developer thinks it is a false positive. | A check exception cannot suppress it. The developer removes the value, or proposes a reviewed change to the permitted patterns with a new permitted reference item. |
| A component starts to write log events for the first time. | The logging check must cover that component in the same pull request. |
| uvicorn writes its startup records, or Alembic writes migration records in the `migrate` container. | These are third-party records. They obey LR-17: JSON in `production`, on standard output, with `component` set to `elims-backend`. |
| A third-party record contains forbidden data. | LR-07 to LR-11d apply. The logging check reports it as a blocking finding. |

## Data and migration impact

None. This specification does not change stored data, the database schema,
or Alembic migrations.

## Security and privacy

- LR-07 to LR-11d apply in all environments, development included. The only
  exception is LR-17b: in `development` and `test`, the error text of a library
  can contain an exception message. Credentials and personal data stay forbidden
  in it.
- A check exception cannot suppress a blocking rule. Only a reviewed change
  to the logging check can change what a blocking rule permits.
- The correlation identifier is not a secret and not a security token. It
  must not be used for authentication or authorization.
- LR-13 and the header validation prevent a correlation identifier that
  identifies a person or a device. The backend rejects each value that is not
  a version 4 UUID, so a client cannot bring a version 1 UUID with a device
  address into a log event.
- The backend accepts only a strict UUID format. This prevents log injection
  through the header: no line breaks, control characters, or long values can
  reach a log event.
- The logging check output must not contain forbidden values (QE-03).
- The runtime part of the logging check finds forbidden values by pattern and
  by field name. It cannot find every person name in free text. It cannot
  inspect events from code that no test runs. The owner accepted this risk
  (see Assumption lifecycle). The security review and code review cover it.

## User-visible behavior and accessibility

No visible change in the user interface. The frontend adds a request header.
No accessibility effect.

## Compatibility and operational constraints

- **Breaking change:** the backend replaces the `X-Request-ID` response
  header with `X-Correlation-ID`. It also replaces the `request_id` log field
  with `correlation_id`. In the repository, only
  `backend/tests/test_security.py` uses the old names. No released client
  uses them. The owner confirmed this rename on 2026-12-06.
- The ELIMS frontend always calls the backend on the same origin through
  `/api`. `frontend/src/app/env.ts` fixes `VITE_API_URL` to `/api`, and the
  Vite dev server proxies `/api` to the backend. Other browser clients from
  the origins in `BACKEND_CORS_ORIGINS` can call the backend cross-origin. For
  them, the backend must accept the `X-Correlation-ID` request header (AC-28).
- The backend already writes its own events as JSON to standard output in all
  environments. Its third-party records (uvicorn and Alembic) are plain text
  today. LR-17 changes them to log events on standard output.
- The uvicorn access log stays disabled (`--no-access-log`), because it
  contains client IP addresses.
- The CLI writes no log events at this time. This delivery adds one CLI log
  event: `cli_started` at level `info`, with no fields other than the
  required fields. It makes LR-16 observable (AC-19, AC-30). It does not
  contain the command arguments, because they can contain credentials. The
  owner confirmed this on 2026-12-06.
- The CLI writes `cli_started` when it starts a command. `elims --help`, `elims`
  without a command, and an unknown command write no log event. The help text or
  a usage error of one command can follow a `cli_started` event.
- The CLI has no product command yet. The tests for AC-19, AC-30, AC-37, and
  AC-39 add a test-only command to the CLI and run it through the ELIMS entry
  point. The released CLI does not contain this command.
- When the backend or the `migrate` container fails in `production`, operators
  no longer see the exception message. They use `error_type`, the stack
  frames, and `invalid_settings`. `backend/docs/configuration.md` states that
  validation errors name the invalid setting. LR-18d keeps this behavior.
- Docker `json-file` log rotation does not change.
- The `main` ruleset requires no status check today (`gh api` on
  2026-12-06: `required_status_checks: []`). The owner must add `ci-ok` to
  the required status checks of the `main` ruleset (AC-33). Without this
  setting, PR-12 is not enforced.
- The logging check jobs are needed jobs of `ci-ok`. A revert removes them and
  their `ci-ok` entries together. `ci-ok` still exists after a revert, so the
  ruleset setting stays valid and no required status waits for a removed
  job.

## Acceptance criteria

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC-01 | PR-01, QE-07 | The ELIMS documentation is built | A reviewer opens the logging rules document | The document contains all the logging rules of this specification in STE-assisted language, and the documentation review passes. |
| AC-02 | PR-01, QE-06 | The ELIMS documentation is built | A developer opens the documentation index | The index links to one logging rules document, and each rule in it has an identifier and at least one example. |
| AC-03 | PR-02 | A test causes a backend log event | The runtime part of the check inspects the event | The check reports a missing `timestamp`, `level`, `component`, or `event` field as a report-only LR-02 finding. |
| AC-04 | PR-02, PR-03 | A test causes a log event with level `warn` or a timestamp without a UTC designator | The runtime part of the check inspects the event | The check reports a report-only LR-03 or LR-04 finding. |
| AC-05 | PR-02, PR-12 | A test-only fixture event that does not contain `component` | The logging check runs on a pull request | The check passes and lists an LR-02 finding as report-only. |
| AC-06 | PR-04 | The rules document is built | A reviewer reads LR-06 | LR-06 is a `should` rule with an example, and the logging check does not report it. |
| AC-07 | PR-05, PR-06, PR-07, PR-12, QE-01 | The forbidden reference set | The logging check runs on each item | The check reports each item as a blocking finding (100% of the set). |
| AC-08 | PR-05 | A test causes an event with a field `password` or a value that is a bearer token | The logging check runs | The check fails with an LR-07 finding. |
| AC-09 | PR-06 | A test causes an event with an email address or a client IP address | The logging check runs | The check fails with an LR-08 finding. |
| AC-10 | PR-06 | A log call has a field named `user_id` | The static part of the check runs | The check fails with an LR-08 finding that names the file and line. |
| AC-11 | PR-07 | A test causes an event with a raw request body or a full query string | The logging check runs | The check fails with an LR-10 finding. |
| AC-12 | PR-07 | A backend route raises an exception whose message contains a canary secret | The request is handled | The `request_failed` event contains `error_type` (LR-11a). It does not contain the message (LR-11d). Stack frames, if present, contain only a module or relative path, a function, and a line (LR-11c). |
| AC-13 | PR-08 | The frontend production bundle runs in a browser, and the backend API is mocked | The health query sends a request | The request contains an `X-Correlation-ID` header with a version 4 UUID. |
| AC-14 | PR-08 | The frontend API client gets one caller-supplied correlation identifier for two calls | Both requests are sent | Both requests contain the same `X-Correlation-ID`. Two calls from different frontend actions send different version 4 UUIDs. |
| AC-15 | PR-08, QE-05 | The Docker Compose stack runs as in the CI `stack` job, and a browser opens the frontend | The health query runs | 100% of backend log events for that request contain the `X-Correlation-ID` value that the browser sent. |
| AC-16 | PR-08 | A request with an invalid `X-Correlation-ID`, for example a value with a line break | The backend handles it | The backend uses a new UUID, writes one `invalid_correlation_id` warning without the received value, and returns the new UUID in `X-Correlation-ID`. |
| AC-17 | PR-09, PR-10 | The backend runs in `production` in the production container stack | Requests are handled | Backend log events appear on standard output, one JSON object per line. |
| AC-18 | PR-09, QE-04 | Samples of production output from the `backend` and `migrate` services of `compose.production.yml`: one run that succeeds, and one run in which `migrate` fails | Each line is parsed and searched for the forbidden data of LR-07 to LR-11d | 100% of lines parse as one JSON object, and 0 lines contain forbidden data. |
| AC-19 | PR-11 | The CLI runs the test-only command | Standard output and standard error are captured separately | The `cli_started` event is only on standard error. Standard output contains only the command output. |
| AC-20 | PR-12 | The `main` ruleset requires `ci-ok`, and a pull request contains a blocking finding | CI runs | The logging check fails, `ci-ok` fails, and GitHub refuses the merge. |
| AC-21 | PR-12, QE-03 | The logging check reports findings for the forbidden reference set | A reviewer searches the check output for each forbidden value | The output contains 0 forbidden values or parts of them. Each finding names the rule and the location. |
| AC-22 | PR-12 | A log call has a check-exception marker for LR-02 with a reason | The logging check runs | The check does not report the LR-02 finding of that call, and it lists the exception with its location and reason. |
| AC-23 | PR-12 | A log call has a check-exception marker without a reason | The logging check runs | The check fails with a blocking finding. |
| AC-24 | QE-02 | The permitted reference set, laboratory data included | The logging check runs on each item | The check reports 0 findings. |
| AC-25 | PR-09, PR-10 | The backend and the `migrate` container run in `production` | uvicorn writes its startup records and Alembic writes its migration records | Each record is one JSON object on standard output, with `component` `elims-backend` and a `logger` field that names the library logger. |
| AC-26 | PR-05, PR-12 | A log call that writes a credential has a check-exception marker for LR-07 with a reason | The logging check runs | The check fails with a blocking finding for the marker, and it still reports the LR-07 finding. |
| AC-27 | PR-02 | The backend handles a request | The backend writes its `http_request` event | The event contains `timestamp` in UTC, `level`, `component` `elims-backend`, `event`, and `correlation_id`. |
| AC-28 | PR-08 | The backend runs with a configured CORS origin | A CORS preflight request from that origin asks to send `X-Correlation-ID` | The backend allows the header. |
| AC-29 | PR-08 | Two backend requests contain the same valid `X-Correlation-ID` | Both requests are handled | All backend log events for both requests contain that `correlation_id`. |
| AC-30 | PR-09, PR-11, QE-04 | The CLI runs the test-only command as a subprocess with `ENVIRONMENT=production` | Standard error is parsed | 100% of standard error lines parse as one JSON object, and standard output contains no log event. |
| AC-31 | PR-12 | The change of one delivered leaf issue is reverted on a branch | The backend handles requests with and without `X-Correlation-ID`, and CI runs | The backend handles both requests without error, and `ci-ok` reports a result without waiting for a removed job. |
| AC-32 | PR-08 | A request with a well-formed UUID that is not version 4, or with the nil UUID, in `X-Correlation-ID` | The backend handles it | The backend treats the value as invalid, as in AC-16. |
| AC-33 | PR-12 | The repository settings of GitHub | The `main` ruleset is read | Its required status checks contain `ci-ok`. |
| AC-34 | PR-08, QE-05 | The first request of the health query fails | The frontend retries the request automatically, and later fetches the health status again | The retry sends the same `X-Correlation-ID` as the request that failed. The later fetch sends a different one. |
| AC-35 | PR-07, PR-09, PR-10, QE-04 | The backend runs in `production`, and its startup raises an exception whose message contains a canary secret, or its port is in use | The backend stops | Standard output contains exactly one `process_failed` event, and its `error_type` is the type of that exception (`OSError` for the port). Each line of standard output and standard error is one JSON object. No line contains the canary secret. The exit status is not zero. |
| AC-36 | PR-09, PR-10, QE-04 | The `migrate` container runs in `production`, and the database is not reachable or the database revision is unknown | The migration stops | The result is the same as in AC-35, and no line contains the database password. |
| AC-37 | PR-09, PR-11, QE-04 | The CLI runs in `production`, and the test-only command raises an exception whose message contains a canary secret | The CLI stops | Standard error contains exactly one `process_failed` event with `error_type`. Each line of standard error is one JSON object. Standard output contains no log event. No line contains the canary secret. The exit status is not zero. |
| AC-38 | PR-09 | One of these configurations: (a) `ENVIRONMENT` is missing; (b) `ENVIRONMENT` has an unknown value; (c) in `production`, `BACKEND_CORS_ORIGINS` is `*`; (d) in `production`, `DATABASE_URL` is missing, uses SQLite, or contains `change-me`; (e) in `production`, `APP_DEBUG` is `true`; (f) (d) and (e) together | The backend or the migration starts | The `process_failed` event lists exactly these names in `invalid_settings`: (a) and (b) `ENVIRONMENT`; (c) `BACKEND_CORS_ORIGINS`; (d) `DATABASE_URL`; (e) `APP_DEBUG`; (f) `DATABASE_URL` and `APP_DEBUG`. No line contains the value of a setting that can hold a credential. |
| AC-39 | PR-05, PR-06 | `ENVIRONMENT` is `development`, set as a variable or only in the `.env` file for the backend, and one of these failures occurs: the backend startup raises an exception, the port is in use, a setting is invalid, the database of a migration is not reachable, or the test-only CLI command raises an exception | The process stops | Standard output or standard error shows the type and the message of the exception. No log event contains a credential or the path of the user home folder. The exit status is not zero. |

## Verification plan

### Reference sets

The forbidden reference set must contain at least one item for each of these
cases:

- a password in a field and in a connection URL;
- a bearer token, a JWT, and an API key;
- an `Authorization` header value and a `Cookie` header value;
- a private key block;
- an email address;
- a client IPv4 address and a client IPv6 address, also in free text;
- a private-range client address, for example `172.18.0.5`, in a field that
  does not start with `instrument_` or `server_`;
- an instrument resource string with an IP address in a field that does not
  start with `instrument_`;
- a pseudonymous user identifier field;
- a person name in a field with a person-name field name;
- a raw request body, a raw response body, and a full query string;
- an exception message that contains a canary secret;
- an absolute stack frame path with a user home folder;
- a check-exception marker without a reason;
- a check-exception marker that names a blocking rule.

The tests of the header validation cover invalid `X-Correlation-ID` values
(AC-16, AC-32). These values are not items of the forbidden reference set.

The permitted reference set must contain at least:

- measurement values with units;
- non-personal sample and instrument identifiers;
- an instrument resource string with an IP address in an `instrument_` field;
- a service IP address in a `server_` field;
- the uvicorn startup text with `0.0.0.0`, and a loopback address;
- a database URL without a password;
- route templates, status codes, and durations;
- a correlation identifier;
- stack frames with module names or relative paths;
- an `error_type` value.

### Minimum evidence contract

| Evidence | Required | Specification rationale | Acceptance criteria |
| --- | --- | --- | --- |
| Focused tests | yes | Each rule, the header validation, the API client, and the check behavior need focused tests. | AC-03 to AC-05, AC-07 to AC-12, AC-14, AC-16, AC-19, AC-21 to AC-24, AC-26 to AC-30, AC-32, AC-34 to AC-39 |
| Regression tests | yes | The backend request handling and existing tests must stay correct after the pipeline change and the rename. | AC-12, AC-16, AC-17, AC-18, AC-25, AC-27 to AC-29, AC-32, AC-38 |
| System validation | yes | Correlation crosses the frontend and backend boundary. | AC-15 |
| Browser validation | yes (strengthened) | The brief does not require it. This specification adds it because the production bundle sends the header from a real browser. | AC-13, AC-15, AC-34 |
| Security review | yes | Credentials, personal data, log injection, check exceptions, and the check output. | AC-07 to AC-12, AC-16, AC-21, AC-24, AC-26, AC-32, AC-35 to AC-39 |
| Migration validation | no | No schema or stored-data change. | None |
| Rollback validation | yes | A revert must leave the backend and CI working. | AC-31 |
| Performance validation | no | No performance threshold in PRD-001. | None |
| Operational validation | yes | Production output format, the CI merge gate, and the ruleset setting. | AC-17, AC-18, AC-20, AC-25, AC-33, AC-36 |
| Documentation review | yes | The rules document is a deliverable. | AC-01, AC-02, AC-06 |
| Human acceptance | yes | `critical` profile. | All |

The contract is the minimum computed from the linked change brief. The
specification may strengthen it. A reduction requires a revised change brief
and its recorded human profile exception; specification text alone cannot
weaken the contract.

### Acceptance-to-evidence mapping

| Acceptance criterion | Evidence types | Environment or boundary | Required artifact |
| --- | --- | --- | --- |
| AC-01, AC-02, AC-06 | Documentation review | Strict MkDocs build | Documentation review record |
| AC-03, AC-04, AC-05 | Focused tests | Root pytest session in the CI `test` job | Test results with report-only findings |
| AC-07, AC-24 | Focused tests, security review | Logging check on the reference sets | Test results; security review record |
| AC-08 to AC-11 | Focused tests, security review | Root pytest session | Test results |
| AC-12, AC-16, AC-32 | Focused tests, regression tests, security review | Backend test suite | Test results |
| AC-13 | Browser validation | Playwright with the production bundle and a mocked API | Playwright result |
| AC-14 | Focused tests | Frontend unit tests (Vitest) | Test results |
| AC-15 | System validation, browser validation | Docker Compose stack as in the CI `stack` job, with a browser | System validation record |
| AC-17, AC-18, AC-25 | Operational validation, regression tests | `compose.production.yml`, `backend` and `migrate` services | Captured log sample and parse result |
| AC-19, AC-30 | Focused tests | CLI test suite, CLI run as a subprocess | Test results |
| AC-20 | Operational validation | GitHub pull request with `ci-ok` required by the `main` ruleset | CI run record with the refused merge |
| AC-33 | Operational validation | GitHub repository settings | Ruleset read record |
| AC-21, AC-26 | Focused tests, security review | Logging check output | Test results; security review record |
| AC-22, AC-23 | Focused tests | Logging check | Test results |
| AC-27, AC-28, AC-29 | Focused tests, regression tests | Backend test suite | Test results |
| AC-31 | Rollback validation | Revert branch with backend tests and CI | Test results; CI run record |
| AC-34 | Focused tests, browser validation | Vitest; Playwright with the production bundle and a mocked API that fails once | Test results; Playwright result |
| AC-35, AC-37 | Focused tests, security review | Backend and CLI run as subprocesses in their test suites | Test results; security review record |
| AC-36 | Focused tests, security review, operational validation | Migration run as a subprocess in the backend test suite; `migrate` service of `compose.production.yml` without a reachable database | Test results; captured log sample |
| AC-38 | Focused tests, regression tests, security review | Backend and migration run as subprocesses in the backend test suite | Test results |
| AC-39 | Focused tests, security review | Backend, migration, and CLI run as subprocesses in their test suites | Test results; security review record |
| All | Human acceptance | Candidate commit | Human acceptance receipt |

## Architecture questions

ADR-001 answers these questions.

1. Which tool or mechanism implements the static part of the logging check,
   and in which CI job it runs.
2. How the runtime part collects the log events that the backend, CLI, and
   package test suites cause.
3. How a package writes log events that carry its own `component` value
   without configuring the output of the process that loads it.
4. How a check-exception marker on a log call is matched to the runtime
   events of that call.
5. Where in the frontend a correlation identifier is created and shared by
   all requests of one frontend action.
6. Whether the rules document and the check configuration come from one
   source, so that they cannot drift.
7. How the report-only class for LR-02 to LR-05 is set and later changed to
   blocking.

## Dependencies

- No dependency on a sibling PRD.
- The owner must add `ci-ok` to the required status checks of the `main`
  ruleset before human acceptance (AC-33). This is a GitHub setting, not a
  code change. Agents must not change it.
- The owner must add the `RELEASE_PLEASE_TOKEN` Actions secret before `ci-ok`
  becomes required. Without it, GitHub starts no CI for release pull requests,
  so they can never be merged (`docs/operations/releases.md`). Agents must not
  create the secret.
- Browser validation uses the existing Playwright setup of the frontend, with
  the production bundle and a mocked API (AC-13).
- System validation uses the Docker Compose stack as the CI `stack` job
  starts it (AC-15).

## Assumption lifecycle

| State | Claim | Owner | Verification or mitigation | Resolution gate or reassessment | Consequence if false |
| --- | --- | --- | --- | --- | --- |
| [ACCEPTED-RISK] | ELIMS does not need to follow a regulatory frame for logging now. Decided by Fabien Meyer on 2026-12-06. Scope: LR-01 to LR-17. | Fabien Meyer | The rules forbid credentials and personal data in all environments. They keep laboratory data, which a frame can need. | Reassess when the owner selects a regulatory frame for ELIMS, for example ISO/IEC 17025, or when a laboratory that uses ELIMS requires one. | A frame can add rules, for example on retention or integrity of logs. A later PRD then changes the rules. |
| [ACCEPTED-RISK] | The logging check cannot find every person name in free text, and it cannot inspect events from code that no test runs. Decided by Fabien Meyer on 2026-12-06. Scope: LR-07 to LR-11d. | Fabien Meyer | Reference sets (QE-01), field-name rules, security review, and code review. | Reassess when forbidden data is found in a log event, or when the frontend-diagnostics PRD extends the check. | Forbidden data can reach a log event without a check finding. |
| Verified | Only `backend/tests/test_security.py` uses `X-Request-ID` or `request_id` in the repository. | Fabien Meyer | `git grep` on 2026-12-06. | Definition approval | A missed consumer breaks when the names change. |

## Open questions

None. On 2026-12-06, Fabien Meyer confirmed these items:

1. **Instrument network addresses.** An IP address is permitted in a field
   whose name starts with `instrument_`. Item 12 extends this decision.
2. **Header and field rename.** `X-Request-ID` becomes `X-Correlation-ID`,
   and `request_id` becomes `correlation_id`.
3. **First CLI log event.** This delivery adds the `cli_started` event, which
   makes LR-16 observable (AC-19, AC-30).
4. **Third-party records.** Records from third-party libraries inside an
   ELIMS process are in scope (LR-17). Found during architecture shaping.
   This widens the PRD term "log event". The PRD stays unchanged.
5. **Start of the check (PRD open question 2).** LR-07 to LR-11d block from
   the start. LR-02 to LR-05 are report-only until the sibling PRD for
   production logs.
6. **Exception messages and stack frames (PRD open question 3).** Stack
   frames are permitted. Exception messages are forbidden (LR-11a to LR-11d).
7. **Check exceptions after product review.** Check exceptions apply only to
   report-only rules (R1).
8. **Backend events in this delivery after product review.** The backend's
   own events go through the host pipeline in this delivery (R2).
9. **Evidence setups after product review.** AC-13, AC-14, and AC-18 use the
   setups that the repository has (R3).
10. **Merge gate after product review.** The logging check jobs are needed
    jobs of `ci-ok`, not separate required checks (R4). After the second
    review (R-1), the owner adds `ci-ok` to the required status checks of
    the `main` ruleset (AC-33).
11. **Correlation header after the second review (R-2).** The backend accepts
    only version 4 UUIDs with the RFC 9562 variant (AC-32).
12. **IP addresses after the second review (R-3).** Only client IP addresses
    are forbidden. Bind, server, service, and instrument addresses are
    permitted under LR-08a.
13. **Runtime check location after the second review (O-8).** The runtime
    part runs in the existing CI `test` job. The static part runs in its own
    job.
14. **Automatic retries after the fourth review (R-A).** An automatic retry is
    part of the same frontend action and shares its correlation identifier.
15. **Failed processes after the fourth review (R-B).** In production, a
    process that stops because of a failure writes a log event: one JSON line
    with `error_type` and no exception message (LR-18).

The definition approval of 2026-12-06 confirmed these consequences of item 15.
Items 16 and 17 change the first two:

- Third-party records at level `error` or `critical` lose their text (LR-17a).
  uvicorn puts full tracebacks in this text.
- The failure event names invalid settings, without their values (LR-18d).
- CLI usage messages stay plain text.
- Failures before the first ELIMS code runs, and killed or crashed processes,
  are outside the rules.

On 2026-12-07, after the sixth review, Fabien Meyer confirmed these items:

<!-- markdownlint-disable MD029 -->

16. **Library error text in development (B-2).** A process removes the error
    text of libraries only when it is not in `development` or `test`.
    Credentials and personal data stay forbidden in all environments (LR-17b).
17. **Invalid settings (B-3).** The failure event names each setting to correct,
    also when a validation rule uses more than one setting (LR-18d).
18. **Stop rule.** If the next product review finds another required problem in
    the rules for failed processes, these rules move to the sibling PRD "Safe,
    structured production logs". Plain-text output of failed processes is then
    an accepted risk until that delivery.

<!-- markdownlint-enable MD029 -->

A prototype of the failure cases on 2026-12-07 found three details. They are not
separate owner decisions. The definition approval confirms them:

- The home folder path in library error text becomes `~` (LR-17b). It can
  contain the name of a person, which PR-06 forbids in all environments.
- The `.env` file can set `ENVIRONMENT` for the backend and the migrations. The
  documented development start uses this file.
- `error_type` names the cause and not the exit that follows it (LR-18a). With
  the port in use, the event otherwise contains only `SystemExit`.

## Approval

The frontmatter records the approval state. Fabien Meyer approved earlier
versions on 2026-12-06 and reopened the specification after each product review
that found required changes. Approval does not authorize implementation before
the issue-plan approval.

## Implementation evidence

None.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 29
  input-bytes: 77611
  estimated-input-tokens: 19403
  output-bytes: 52421
  estimated-output-tokens: 13105
  exact-context-used: unavailable
```
