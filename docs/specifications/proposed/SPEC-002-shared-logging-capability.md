---
id: SPEC-002
title: Shared logging capability and Grafana log search
status: proposed
owner: Fabien Meyer
created: 2026-11-27
updated: 2026-11-28
approved_by: null
approved_at: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_prd: PRD-002
related_decisions: [ADR-005, ADR-006]
---

## Summary

This specification defines the externally observable behavior of the shared logging capability in `elims-utils`, of its use in the backend, of the log events of the frontend container, and of log search in Grafana in the development Docker stack.

The logging capability writes log events in one shape to three possible outputs: a human-readable console, JSON on standard output, and rotating files. It protects sensitive data before every output. It attaches context to the events of a scope. It never stops the work that writes an event.

This specification does not select the underlying logging library, the log store, or the log collector. It does not define code interfaces such as function names. Choices that need architecture shaping are in "Architecture questions". Rules that come from a proposal that the owner approved name the open question (OQ) in brackets.

### Terms

| Term | Meaning |
| --- | --- |
| Logging capability | The shared logging behavior that `elims-utils` supplies. |
| Event | One log record. It has a level, a fixed message, and fields. |
| Message | The fixed text of an event, written in the key `event`. |
| Named field | A key and value that a caller gives with one event. |
| Context field | A key and value that a caller binds to a scope. |
| Scope | A part of a run in which context fields apply, for example one HTTP request. |
| Application | The program that owns the process and configures logging: the backend, `elims-cli`, Alembic through the backend, or a script. |
| Package | A Python library that an application imports, for example `elims_database`. |
| Consumer | An application or a package that writes events through the logging capability. |
| Output | A destination for events: `console`, `json`, or `file`. |
| Operator | A person who sets the environment of a process or of the Docker stack. |
| Protected name | A field name whose value the logging capability replaces with the marker. |
| Marker | The fixed text `[REDACTED]`. |
| Withheld event | An event that replaces an event that the logging capability cannot check. |
| Underlying library | The logging library that the logging capability uses internally. |
| Standard logging module | The Python standard-library `logging` module. |
| Interactive terminal | A destination stream that is connected to a terminal that a person reads. |
| Development Docker stack | The stack in `compose.yml` started with the `observability` profile. |
| Frontend container | The `frontend` service in `compose.yml`: the web server that serves the frontend and forwards `/api/` to the backend. |
| Path segment | A part of a URL path between two `/` characters. The path `/api/users/42` has three segments. |
| Log store | The service that keeps log events for Grafana. The architecture stage selects it. |
| Log collector | The service that reads container output and sends it to the log store. The architecture stage selects it. |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PRD-002-R01 | Business rules K03 | AC01, AC72 |
| PRD-002-R02 | Business rules B01 | AC02 |
| PRD-002-R03 | Business rules C01, E05 | AC01 |
| PRD-002-R04 | Business rules C01, O01 | AC03 |
| PRD-002-R05 | Business rules K01 | AC01, AC07 |
| PRD-002-R06 | Business rules C06, B05, B06 | AC04, AC20, AC21 |
| PRD-002-R07 | Business rules C05 | AC05 |
| PRD-002-R08 | Business rules C06, L03 | AC06, AC15 |
| PRD-002-R09 | Business rules K01 | AC07 |
| PRD-002-R10 | Business rules B01, K06 | AC02, AC72 |
| PRD-002-R11 | Business rules B02 | AC16, AC19 |
| PRD-002-R12 | Business rules B03, E12 to E14 | AC17 |
| PRD-002-R13 | Business rules B04, B10 | AC18 |
| PRD-002-R14 | Business rules C01, C02, C04 | AC08, AC13, AC14 |
| PRD-002-R15 | Business rules C01, C02 | AC08, AC14 |
| PRD-002-R16 | Settings S01; Business rules C02 | AC09, AC12 |
| PRD-002-R17 | Settings S02; Business rules C02 | AC10, AC12 |
| PRD-002-R18 | Settings S03 to S06; Business rules C02 | AC11, AC12 |
| PRD-002-R19 | Business rules O01, O06, E10 | AC22, AC27 |
| PRD-002-R20 | Business rules O05, O14, O15, O07 | AC23, AC26 |
| PRD-002-R21 | Business rules O05, O16, O07 | AC24, AC26 |
| PRD-002-R22 | Settings S07; Business rules O05, O14 | AC25 |
| PRD-002-R23 | Business rules O03, O13 | AC28, AC33 |
| PRD-002-R24 | Business rules O03 | AC28 |
| PRD-002-R25 | Settings S03; Failure behavior F01 | AC12 |
| PRD-002-R26 | Business rules O08, O10 | AC30, AC32 |
| PRD-002-R27 | Settings S04, S05; Business rules O08 | AC29 |
| PRD-002-R28 | Settings S06; Business rules O09 | AC31 |
| PRD-002-R29 | Business rules G01, G03, G04, G05 | AC60, AC67, AC68 |
| PRD-002-R30 | Business rules FC01, G04, G05 | AC56, AC61 |
| PRD-002-R31 | Business rules G02, G08, G11 | AC62, AC63, AC64, AC83 |
| PRD-002-R32 | Business rules G06 | AC65 |
| PRD-002-R33 | Business rules E02, FC07 | AC34 |
| PRD-002-R34 | Business rules E03, L01 | AC34 |
| PRD-002-R35 | Business rules E05 | AC34 |
| PRD-002-R36 | Business rules E07, E08, E11 | AC35, AC36 |
| PRD-002-R37 | Business rules X01, X02 | AC38, AC39 |
| PRD-002-R38 | Business rules X04 | AC40, AC41, AC82 |
| PRD-002-R39 | Business rules B04, B11, FC02 | AC18, AC58 |
| PRD-002-R40 | Business rules P01, P02, P04 | AC42, AC79 |
| PRD-002-R41 | Business rules P01, P02, P04, FC03, FC04, FC06, G09 | AC43, AC57, AC77, AC78, AC79 |
| PRD-002-R42 | Business rules P01, P04, B02, FC01, FC04, FC06, G09, G10 | AC16, AC44, AC56, AC59, AC70, AC77, AC78 |
| PRD-002-R43 | Business rules P01, P02 | AC45, AC79 |
| PRD-002-R44 | Business rules P07 | AC42 |
| PRD-002-R45 | Business rules P07 | AC42 |
| PRD-002-R46 | Business rules P07, C06 | AC06 |
| PRD-002-R47 | Business rules E12 to E14; Failure behavior F11 | AC17, AC47, AC52 |
| PRD-002-R48 | Business rules P04, E09 | AC37, AC42, AC43, AC44, AC46 |
| PRD-002-R49 | Business rules P09, P10 | AC48 |
| PRD-002-R50 | Business rules P11 | AC49 |
| PRD-002-R51 | Business rules P06 | AC50 |
| PRD-002-R52 | Business rules P08 | AC51 |
| PRD-002-R53 | Business rules K07 | AC75 |
| PRD-002-R54 | Failure behavior F02, F09 | AC53, AC69 |
| PRD-002-R55 | Business rules O17, O18; Failure behavior F03, F14 | AC54, AC80, AC81 |
| PRD-002-R56 | Failure behavior F02, F14 | AC55, AC80 |
| PRD-002-R57 | Failure behavior F02, F14 | AC53, AC80 |
| PRD-002-R58 | Business rules K02 | AC71 |
| PRD-002-R59 | Business rules K03 | AC72 |
| PRD-002-R60 | Business rules K04 | AC73 |
| PRD-002-R61 | Business rules G07 | AC66 |
| PRD-002-Q01 | Verification plan | AC76 |
| PRD-002-Q02 | Business rules P01 to P05 | AC42, AC43, AC44, AC79 |
| PRD-002-Q03 | Business rules E10, O05, O14 | AC22, AC25 |
| PRD-002-Q04 | Business rules K07 | AC75 |
| PRD-002-Q05 | Business rules K05 | AC74 |
| PRD-002-Q06 | Failure behavior F02, F03, F14 | AC53, AC54, AC80 |
| PRD-002-Q07 | Business rules G01 to G05 | AC60, AC61 |

All 61 PRD requirements and all 7 quality expectations are covered.

## Workflows and state transitions

### W1. Configure a process

1. The application starts. Until W1 completes, rule C05 applies.
2. The application gives its values in one configuration step (C01): the minimum level, the outputs, the file settings, and any added protected names.
3. The logging capability reads the operator settings S01 to S07.
4. For each setting, it selects the operator value, else the application value, else the built-in default (C02).
5. It validates all selected values before any output starts (C03).
6. If a value is not valid, the process stops with F01. No output starts.
7. If all values are valid, the outputs start, and C06 applies to the standard logging module.

### W2. Write an event

1. A consumer writes an event with a level, a message, and named fields. It may also attach an exception.
2. If the level is below the minimum level, no output receives the event (L02).
3. The logging capability adds `timestamp`, `level`, and `component`, and the context fields of the current scope (E01 to E09, X01).
4. It applies the protection (P01 to P12).
5. It gives the protected event to each started output (O01 to O03).
6. If an output fails, F02 or F03 applies. The consumer continues.

### W3. Backend request scope

1. A request arrives. The backend creates a new request identifier (B04).
2. The backend opens a scope with the context field `request_id`.
3. Every event of the backend, of packages, and of the standard logging module in this scope carries `request_id`.
4. The backend writes one `http_request` event (B02), or one `request_failed` event (B03).
5. The response carries `X-Request-ID`. The scope ends.

### W4. File lifecycle

States of a file: **active** (receives events), **rotated** (`<path>.1` to `<path>.<N-1>`), **deleted**.

| From | Event | To |
| --- | --- | --- |
| No file | First event after start-up with file output on | Active |
| Active | The next event would make the file larger than S04 | Rotated as `<path>.1`. Each rotated file `<path>.k` becomes `<path>.k+1`. A new active file starts. |
| Rotated | Its number would be equal to or more than S05 | Deleted |
| Rotated | S06 is set, and the last change of the file is older than S06 days, at start-up or at a rotation | Deleted |

### W5. Output state

| From | Event | To |
| --- | --- | --- |
| Working | A write to the output fails | Failed. One report on standard error (F02). |
| Failed | A later write fails | Failed. No new report. |
| Failed | A later write succeeds | Working. No report. |

The logging capability tries each later event on a failed output.

### W6. Start log search in the development Docker stack

1. The operator starts the stack with the `observability` profile.
2. If `GRAFANA_ADMIN_PASSWORD` is not set, is empty, or is `change-me`, Grafana does not start (G02).
3. Otherwise Grafana, Prometheus, the log store, and the log collector start with no manual step (G01).
4. The log collector reads the output of the collected services (G04) and sends it to the log store.
5. A signed-in operator searches the events in Grafana (G05, G06).
6. The log store deletes events after 15 days (G07).

## Business rules

### Configuration

| ID | Rule |
| --- | --- |
| C01 | An application must configure the logging capability in one step. This step sets the minimum level, the outputs, the file settings, and the added protected names. |
| C02 | For each setting, the value that applies must be the operator value (S01 to S07), else the application value, else the built-in default. The built-in defaults are: level `info`; outputs `console` [OQ2]; file settings as in S04 to S06. |
| C03 | The logging capability must validate all values before any output starts. |
| C04 | A second configuration step in the same process must replace the first completely [OQ11]. |
| C05 | Before an application configures the logging capability, or when it never does, events from ELIMS packages must go to the standard logging module, after protection, with the logger name equal to the component. The logging capability must not add a handler or change a level of the standard logging module in this state [OQ1]. |
| C06 | After configuration, each event that any code writes through the standard logging module must go through the logging capability. Each such event must appear exactly once in each started output. |

### Levels

| ID | Rule |
| --- | --- |
| L01 | The levels, from low to high, are `debug`, `info`, `warning`, `error`, and `critical`. |
| L02 | An event below the minimum level must not reach any output. |
| L03 | A standard logging level must map to the highest level in L01 that is not above it: 10 `debug`, 20 `info`, 30 `warning`, 40 `error`, 50 `critical`. A number below 10 must map to `debug` [OQ15]. |

### Event shape

| ID | Rule |
| --- | --- |
| E01 | In the `json` and `file` outputs, each event must be one JSON object on one line, in UTF-8. |
| E02 | `timestamp` must be the time of the event in UTC, in the form `YYYY-MM-DDTHH:MM:SS.ffffffZ`. |
| E03 | `level` must be one of the names in L01, in lowercase. |
| E04 | `event` must be the message. |
| E05 | `component` must be set with no action by the caller. For ELIMS packages it must be the import name (`elims_utils`, `elims_database`, `elims_com`, `elims_instruments`, `elims_cli`). For the backend it must be `backend`. For the frontend container it must be `frontend`. For other code that writes through the standard logging module, it must be the first part of the logger name, for example `uvicorn` or `alembic`. For the root logger it must be `root`. |
| E06 | Named fields and context fields must be keys at the top level of the event. |
| E07 | The keys `timestamp`, `level`, `event`, `component`, `error_type`, and `traceback` are reserved. A named field or a context field with a reserved name must be written under the key `field_<name>` [OQ7]. |
| E08 | When a named field and a context field have the same name, the named field must apply [OQ7]. |
| E09 | A JSON string, number, boolean, null, array, or object must be written as it is. Any other value must be written as its text form. Protection applies to the text form. |
| E10 | In the `console` output, an event must be one line in this order: timestamp, level text, component, message, then each field as `key=value`. A text value that contains a space must be in double quotes. The level text must always be present, with and without color. |
| E11 | The ELIMS documentation must define the event shape: each key, its type, the reserved keys, and one example each for the backend, a package, and the frontend container. |
| E12 | When an event carries an exception, `error_type` must be the name of the exception class [OQ6]. |
| E13 | When an event carries an exception, `traceback` must list, for each exception in the chain, its class name and its frames as file, line number, and function name [OQ6]. |
| E14 | The exception message, source lines, and local values must not be written in any output [OQ6]. |

### Context

| ID | Rule |
| --- | --- |
| X01 | A caller must be able to open a scope with context fields. Every event in the scope must carry them, from any component, including events of the standard logging module. |
| X02 | In a nested scope, the inner fields must be added to the outer fields. An inner field with the same name must apply. When the inner scope ends, the outer fields must apply again. |
| X03 | After a scope ends, its fields must not appear in events. |
| X04 | The fields of a scope must appear in the events of the task or thread that opened the scope, in the asynchronous tasks that it starts in the scope, and in the threads that the application framework starts to run the work of the scope, for example the worker threads of the backend for synchronous routes. A thread that code starts itself must not receive the fields [OQ10, OQ23]. |
| X05 | Context fields must receive the same protection as named fields. |

### Outputs

| ID | Rule |
| --- | --- |
| O01 | The `console` output must write to standard error in the form E10 [OQ3]. |
| O02 | The `json` output must write to standard output in the form E01 [OQ3]. |
| O03 | The `file` output must be off unless the selected outputs include `file`. It must write to the file at S03 in the form E01 [OQ4]. |
| O04 | The outputs `console` and `json` must not be selected together [OQ3]. |
| O05 | Color must be used only in the `console` output, and only on the level text. |
| O14 | Color must be used only when standard error is an interactive terminal and `NO_COLOR` is not set or is empty. |
| O15 | Each level must have a different color. |
| O16 | All output other than the color in O05 must contain no ANSI escape sequence. |
| O06 | In the `console` output, control characters in values, for example a line break or an escape character, must be written in escaped form, so that one event stays on one line [OQ9]. |
| O07 | Color must work in Windows Terminal, in the integrated terminal of VS Code, and in Linux and macOS terminals that support ANSI color. In a terminal that cannot show color, the output must contain no raw escape sequence [OQ15]. |
| O08 | Before an event would make the active file larger than S04 bytes, the active file must rotate as in W4. There must be at most S05 files, the active file included. |
| O09 | When S06 is set, at start-up and at each rotation, each rotated file whose last change is older than S06 days must be deleted. |
| O10 | One event must never be split across files. An event that alone is larger than S04 bytes must be replaced in the file by an event with `timestamp`, `level`, `component`, and `event` equal to `log_event_too_large` [OQ5]. |
| O11 | At start-up with `file` selected, the parent directory of S03 must exist and the file must be writable. Otherwise F01 applies. |
| O12 | One file path must be used by one process at a time. The documentation must state this. The behavior when two processes use the same path is not defined [OQ4]. |
| O13 | On Linux and macOS, a new log file must be readable and writable by its owner only [OQ4]. |
| O17 | Events that wait for a slow output must be kept in a limited queue. The documentation must state the size of the queue. When the queue is full, the logging capability must drop the new event (F14) [OQ22]. |
| O18 | When the process ends normally, the logging capability must write the events that are in the queue before the process exits. It must wait at most 5 seconds. Events that are still in the queue after that time are lost. Events in the queue are also lost when the process ends abnormally [OQ22]. |

### Protection of sensitive data

| ID | Rule |
| --- | --- |
| P01 | The default protected names are: `password`, `passwd`, `pwd`, `passphrase`, `secret`, `token`, `access_token`, `refresh_token`, `api_key`, `secret_key`, `private_key`, `access_key`, `authorization`, `cookie`, `set_cookie`, `database_url`, `connection_string`, `dsn`, `email`, `first_name`, `last_name`, `full_name`, `display_name`, `surname`, `username`, `phone`, `phone_number`, `body`, `request_body`, `query`, `query_string` [OQ20]. |
| P02 | A field name matches a protected name when its normalized form equals the normalized protected name, or ends with it. The normalized form has all letters in lowercase and all `-` and `_` removed. For example `API-Key` and `apikey` match `api_key`. The names `db_password`, `client_secret`, `user_email`, and `access_token` match through `password`, `secret`, `email`, and `token`. The names `token_count` and `max_tokens` do not match. The name `sql_query` matches `query`, so its value is masked [OQ20]. |
| P03 | The value of a matching field must be replaced by the marker, whatever its type. The check must apply at all depths of objects and arrays. |
| P04 | In the message, in all text values at all depths, and in the text form of other values, the parts in P04a to P04d must be replaced [OQ9]. |
| P04a | An email address must be replaced by the marker. In each line of the `frontend` service (G09), an email address in which `@` is written as `%40` must also be replaced by the marker [OQ26]. |
| P04b | The token after `Bearer` (any case) must be replaced by the marker. |
| P04c | The user and password part of a URL (`scheme://user:password@`) must be replaced by `scheme://[REDACTED]@`. |
| P04d | The query string of a URL or of a path that starts with `/`, from `?` to the next space, quote, or end of text, must be replaced by `?[REDACTED]`. |
| P05 | P03 must apply before P04. |
| P06 | A consumer must be able to add protected names. P02 applies to them. They must apply to all events written in the process after the addition. They cannot be removed. |
| P07 | The protection must apply by default, to every event, before every output, including events of the standard logging module and events in the state C05. |
| P08 | No setting, configuration value, or public operation may remove a default protected name or turn off the protection. The level `debug` must not change the protection. |
| P09 | A value at a depth of more than 10 levels of objects or arrays must be replaced by the marker [OQ8]. |
| P10 | When the protection of one value fails, for example because its text form cannot be made, that value must be replaced by the marker, and the rest of the event must be written. |
| P11 | When the logging capability cannot check an event as a whole, it must write a withheld event in its place. The withheld event must contain only `timestamp`, `level` (the level of the original event), `component` (or `unknown`), and `event` equal to `log_event_withheld`. |
| P12 | Numbers, booleans, and null must not be changed by P04. |

### Backend

| ID | Rule |
| --- | --- |
| B01 | The backend must configure the logging capability at start-up with the application values: level `info` and outputs `json`. It must have no other logging setup. |
| B02 | For each request that a route handles, the backend must write one `http_request` event with `method`, `route` (the route template, or `unmatched`), `status`, `duration_ms` (milliseconds with 2 decimals), and `request_id`. The level must be `info` for a status below 400, `warning` from 400 to 499, and `error` from 500 [OQ12]. |
| B03 | For an error that no route handles, the backend must write one `request_failed` event at level `error` with `error_type` and `request_id`. The response must have status 500, the body `Internal server error`, and the header `X-Request-ID`. |
| B04 | For each request, the backend must create a new random request identifier (UUID version 4 text). |
| B05 | The backend server must not write access events of its own. Its start, stop, and error events must go through the logging capability (C06). |
| B06 | When Alembic runs through the backend, for example in the `migrate` service, its events must go through the logging capability in the form E01 on standard output. The logging sections of `alembic.ini` must not add their own output. |
| B07 | The backend must not write the full URL, a query string, a request body, or a response body in any event. |
| B08 | After configuration, an exception that no code handles must be written as an event at level `critical` in the form E12, not in the default form of the Python interpreter (F11) [OQ6]. |
| B09 | The backend must ignore a request identifier that the client sends. |
| B10 | The backend must return the request identifier in the `X-Request-ID` response header of every response. |
| B11 | The backend must bind the request identifier as the context field `request_id` for the request scope, also for the threads in X04. |

### Frontend container

| ID | Rule |
| --- | --- |
| FC01 | For each request, the web server must write one event on standard output in the form E01 with `timestamp`, `level`, `event` equal to `http_request`, `component` equal to `frontend`, `method`, `path` (FC06), `status`, and `duration_ms` (FC07). |
| FC02 | For a request to `/api/` that the backend answers, the event must also carry `request_id` equal to the `X-Request-ID` header of the backend response. For other requests, the key must not be present [OQ13]. |
| FC03 | The events of the frontend container must not contain the client address, the user agent, the referrer, cookies, authorization headers, or request or response bodies [OQ13, OQ16]. |
| FC04 | The web server in the frontend container must write no error log events. A request that fails must stay visible as an `http_request` event with its status (FC05). Before the web server reads its configuration, it may write start-up lines on standard error. These lines contain no request data [OQ13, OQ18]. |
| FC05 | The level of an `http_request` event must be `info` for a status below 400, `warning` from 400 to 499, and `error` from 500. |
| FC06 | The `path` of an `http_request` event must be the request path without the query string and without the host. It must keep at most the first two segments. When the request path has more than two segments, `path` must be the first two segments followed by `/*`. The path `/` must stay `/` [OQ19]. |
| FC07 | In the events of the frontend container, `timestamp` must have the form in E02 with a fraction of three digits from the web server, followed by `000`. `duration_ms` must be a whole number of milliseconds [OQ21]. |

### Grafana log search

| ID | Rule |
| --- | --- |
| G01 | A start of the development Docker stack with the `observability` profile must start Grafana, Prometheus, the log store, and the log collector with no manual step. |
| G02 | Grafana must not start when `GRAFANA_ADMIN_PASSWORD` is not set, is empty, or is `change-me`. The message must name `GRAFANA_ADMIN_PASSWORD`. A start of the stack without the `observability` profile must not need this variable [OQ14]. |
| G03 | Grafana must have a provisioned data source for the log store. The existing Prometheus data source and the dashboard "ELIMS backend overview" must stay. |
| G04 | The log collector must collect the output of the `backend`, `migrate`, and `frontend` services only [OQ14]. |
| G05 | An event must be searchable in Grafana no more than 60 seconds after a collected service writes it [OQ14]. |
| G06 | A signed-in operator must be able to filter events by `level`, by `component`, and by `request_id` and the other top-level fields of a JSON event. |
| G07 | The log store must keep events for 15 days. It must delete each event no later than 16 days after its time [OQ14]. |
| G08 | Anonymous access and sign-up in Grafana must be off. The log store, the log collector, and any service that gives the log collector access to Docker must not publish a port on the host [OQ14]. |
| G09 | The events in Grafana must be the protected events of the collected services. The log collector must not change the line of a collected service. The only changes allowed are the replacements in P04a to P04d in each line of the `frontend` service, and in each line that is not JSON (G10). The log collector must attach the service name, `level`, and `component` to the line as labels. A label is index data, and it is not part of the stored line [OQ19, OQ26]. |
| G10 | A line of collected output that is not a JSON event must be kept as a text event with `component` equal to the service name and `level` equal to `unknown`. The parts in P04 must be replaced in it before it is stored [OQ17]. |
| G11 | A service that gives the log collector access to Docker must allow read calls only. It must refuse each call that creates, changes, or deletes a container, an image, a network, or a volume. |

### Repository and compatibility

| ID | Rule |
| --- | --- |
| K01 | A repository check must fail when Python code outside `packages/elims-utils/src` imports the underlying library. This includes the backend, the packages, the tests, and the scripts. The failure must name the file and the line. The check finds import statements. It does not find a dynamic import, for example through `importlib` or `__import__`. This is a known limit. |
| K02 | The existing public API of `elims-utils`, `utc_now`, must keep its behavior and its import path. |
| K03 | The logging capability must be part of the public API exported from `elims_utils`. The release that adds it must be a minor version and must have a changelog entry. |
| K04 | `elims_utils` must import and work when no web framework is installed. Its package metadata must not list a web framework. |
| K05 | `elims-utils` must build and pass its tests alone, with strict type checks. |
| K06 | The change of the backend (B01 to B11) must be in the same release as the logging capability. |
| K07 | The documentation must describe: use; configuration and the settings S01 to S07; the outputs; the event shape (E11); the protected names and the patterns; the rule that a message is fixed text and that variable data goes in named fields; the known limit that names of people in free text are not found; the name-matching rule and its trade-offs (P02); the path limit of the frontend container and its residual risk (FC06); the file limits and the queue (S04 to S06, O17, O18); the one-process-per-file rule (O12); access to Grafana; and the security and privacy effects. |

## Inputs, outputs, and validation

### Operator settings

An empty value counts as not set. Names and list items are not case-sensitive. Spaces around list items are ignored.

| ID | Setting | Allowed values | Default when not set |
| --- | --- | --- | --- |
| S01 | `ELIMS_LOG_LEVEL` | `debug`, `info`, `warning`, `error`, `critical` | The application value, else `info` |
| S02 | `ELIMS_LOG_OUTPUTS` | A comma-separated list of `console`, `json`, `file`. Each item at most once. `console` and `json` not together (O04). | The application value, else `console` [OQ2] |
| S03 | `ELIMS_LOG_FILE_PATH` | A file path whose parent directory exists. Necessary when S02 includes `file`. Ignored otherwise. | The application value, else none |
| S04 | `ELIMS_LOG_FILE_MAX_BYTES` | An integer from 1024 | The application value, else 10485760 (10 MiB) |
| S05 | `ELIMS_LOG_FILE_MAX_FILES` | An integer from 2 [OQ25] | The application value, else 3 |
| S06 | `ELIMS_LOG_FILE_MAX_AGE_DAYS` | An integer from 1 | The application value, else no age limit |
| S07 | `NO_COLOR` | Any text | Not set. A value that is not empty turns off color. |

The disk limit for one application is S04 multiplied by S05. With the defaults, it is 3 files of 10 MiB. In PRD-002-R27, "10 MB" means 10 MiB, which is 10485760 bytes.

### Docker stack setting

| Setting | Allowed values | Effect |
| --- | --- | --- |
| `GRAFANA_ADMIN_PASSWORD` | Any text that is not empty and is not `change-me` | Necessary to start Grafana in the `observability` profile (G02). The value must never appear in an output. |

### Event example

A backend event in the `json` output:

```json
{"timestamp": "2026-11-27T10:15:02.418233Z", "level": "info", "event": "http_request", "component": "backend", "method": "GET", "route": "/items/{item_id}", "status": 200, "duration_ms": 3.42, "request_id": "0b9e4c1a-6f2d-4a7e-9c55-2f1d8e3b7a10"}
```

The same event in the `console` output:

```text
2026-11-27T10:15:02.418233Z info     backend http_request method=GET route=/items/{item_id} status=200 duration_ms=3.42 request_id=0b9e4c1a-6f2d-4a7e-9c55-2f1d8e3b7a10
```

## Permissions and access control

- The logging capability has no user roles. The application and the operator control it through C01 and S01 to S07.
- No consumer may turn off or reduce the protection (P08).
- In Grafana, only signed-in users can see events (G08). The admin account uses `GRAFANA_ADMIN_PASSWORD` (G02). Creation of more Grafana users is outside this specification.
- The log store and the log collector are not reachable from the host (G08). Events are visible only through Grafana.
- On Linux and macOS, log files are readable by their owner only (O13).

## Failure behavior and edge cases

| ID | Condition | Behavior |
| --- | --- | --- |
| F01 | A setting is not valid at start-up: unknown level; unknown, repeated, or empty output item; `console` with `json`; `file` without S03; a missing parent directory or a file that cannot be written; S04 below 1024; S05 below 2 [OQ25]; S06 below 1; a value that is not an integer. | The process stops before it does other work, with an exit status that is not 0. One message on standard error names the setting, the given value, and the allowed values or the condition. No output starts. |
| F02 | A write to an output fails, for example a full disk or a closed stream. | The operation that writes the event continues. No error reaches the consumer. The other outputs continue (W5). One line on standard error, once per output for each run of the process: `ELIMS logging: output "<name>" failed (<error type>). Events for this output can be missing.` If standard error is the failed output, no report is written. |
| F03 | An output is not available or does not accept data. | The operation that writes the event must not wait for the output. Events for that output are lost while it is not available. F02 applies for the report. |
| F04 | The protection of one value fails. | P10. |
| F05 | The logging capability cannot check an event. | P11. |
| F06 | One event is larger than S04. | O10. |
| F07 | A standard logging event has a level number that is not in L03. | L03. |
| F08 | `GRAFANA_ADMIN_PASSWORD` is not valid. | G02. |
| F09 | The log store or the log collector is stopped. | The backend and the frontend continue with no change in their responses. Events that Docker still holds in the container output when the collector starts again must appear in Grafana within 60 seconds after the start. |
| F10 | A field has a reserved name. | E07. |
| F11 | An exception that no code handles, after configuration. | B08 for the backend. For other applications, the same form: one event at level `critical` in the form E12. Before configuration, the default form of the Python interpreter applies. This is a known limit. |
| F12 | Events before configuration, or with no configuration. | C05. |
| F13 | The web server in the frontend container meets an error condition, for example an upstream that is not available or a request body that is too large. | No error log event is written (FC04). The failed request appears as an `http_request` event with its status and level (FC05). The cause of the failure is not in the log. This is a known limit. |
| F14 | The queue of an output is full (O17). | The logging capability drops the new event. The operation that writes the event continues and does not wait. One line on standard error, once for each run of the process: `ELIMS logging: events were dropped because the output queue is full.` [OQ22] |

## Data and migration impact

- No database schema change and no Alembic migration.
- The Docker stack gets the log store and the log collector in the `observability` profile, with one more volume for the log store.
- Grafana gets one more provisioned data source. The existing provisioning stays (G03).
- The backend JSON output gets the key `component`. The level of `http_request` events changes for statuses from 400 [OQ12]. The other keys stay.
- The output of the frontend container changes to the form FC01 in all environments that use the frontend image, including production.
- The web server in the frontend container stops writing error log lines in all of those environments (FC04). Operators who read them must use the status of the `http_request` events.
- The logging sections of `alembic.ini` stop having an effect (B06).
- No existing log data moves.

## Security and privacy

- Protection by name (P01 to P03) and by pattern (P04) applies before every output (P07). No consumer can turn it off (P08).
- Exception messages, source lines, and local values never reach an output (E12). The backend keeps the route template and the error type (B02, B03, B07).
- The frontend container writes no client address, user agent, referrer, cookies, or query strings (FC01, FC03, FC04).
- Console output escapes control characters, so that a value cannot make a false event line (O06).
- Grafana needs sign-in, and refuses the default password (G02, G08). The log store has no host port (G08).
- Log files are readable by their owner only on Linux and macOS (O13).
- Residual risk: a name of a person in free-text message text is not found. The message rule in the documentation (K07) and code review reduce this risk. PRD-002 accepts it.
- Residual risk: an exception that no code handles before configuration uses the default Python form, which includes the message (F11).
- Residual risk: the web server in the frontend container has no error log (FC04). Operators lose the cause of a failed request, and the start-up lines before the web server reads its configuration can still reach standard error (F13).
- Residual risk: the `path` of a frontend event keeps its first two segments (FC06). An identifier or a name in those segments is stored in Grafana. The collector masks only the parts in P04a to P04d there, with the `%40` form of P04a. The container output that Docker keeps is not masked by the collector [OQ19].
- Residual risk: a field is protected only when its name matches P02. A field with another name, for example `contact`, receives only the pattern protection in P04 [OQ20].
- Residual risk: events in the queue are lost when a process ends abnormally, and are dropped when the queue is full (O17, O18, F14).
- Known limit: the repository check K01 finds import statements and does not find dynamic imports.
- Laboratory sample data is not protected at this stage (PRD-002 Q12).

## User-visible behavior and accessibility

- Console events are one line each, with the level as text (E10). Color is an added signal only (O05). This satisfies PRD-002-Q03.
- `NO_COLOR` turns off color with no code change (S07).
- An invalid setting gives one clear message that names the setting and the allowed values (F01).
- A failed output gives one clear message (F02).
- The documentation (K07) describes the settings, the outputs, the event shape, and the protection.

## Compatibility and operational constraints

- `utc_now` stays unchanged (K02). The capability is a minor-version addition to `elims-utils` (K03).
- `elims_utils` does not depend on a web framework (K04).
- The backend keeps its current JSON keys and adds `component` (B01, B02).
- The backend and the capability ship in the same release (K06).
- The production stack gets no Grafana, log store, or log collector. The backend and frontend container output in production follow B01 to B11 and FC01 to FC07. In every environment, including production, the frontend container changes its log format and writes no error log (FC01, FC04) [OQ24].
- Python 3.13 applies.

## Acceptance criteria

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC01 | R01, R03, R05 | A test package that imports only `elims_utils`, in a process configured with output `json`. | The package writes an `info` event `item_added` with the field `count` equal to 2. | Standard output has one JSON event with `level` `info`, `event` `item_added`, `component` equal to the package import name, and `count` 2. The package source has no import of the underlying library. |
| AC02 | R02, R10 | The backend with no `ELIMS_LOG_*` setting. | A client sends a request to an existing route. | Standard output has one `http_request` event with the keys of B02 and `component` `backend`. |
| AC03 | R04 | `elims-cli` with its application value `console`, standard error not a terminal. | A command writes an event. | The event is on standard error in the form E10 with `component` `elims_cli`. Standard output has no event. |
| AC04 | R06 | The backend process. | One request makes the backend, a package, and a standard logging logger each write one event. | The three events are in the same output, in the same shape, with the same `request_id`. |
| AC05 | R07 | A host script that sets a handler and the level `warning` on the standard root logger, and does not configure the logging capability. | The script imports each ELIMS package, and a package writes a `warning` event with the field `password`. | The handlers and levels of the standard logging module are unchanged. The host handler receives the event with logger name equal to the component and `password` equal to the marker. |
| AC06 | R08, R46 | A process configured with `json`. | A standard logging logger `thirdparty` writes `warning("x %s", "y")` with the extra field `password`. | Exactly one JSON event has `level` `warning`, `component` `thirdparty`, `event` `x y`, and `password` `[REDACTED]`. |
| AC07 | R05, R09 | A Python file outside `packages/elims-utils/src` that imports the underlying library. | The repository check runs. | The check fails and names the file and the line. Without that file, the check passes. |
| AC08 | R14, R15 | An application that configures level `warning` and output `json` in one step, with no operator setting. | Code writes one `info` event and one `warning` event. | Only the `warning` event is on standard output. |
| AC09 | R16 | The application value `info` and `ELIMS_LOG_LEVEL=DEBUG`. | Code writes a `debug` event. | The `debug` event is written. |
| AC10 | R17 | The application value `json` and `ELIMS_LOG_OUTPUTS=console`. | Code writes an event. | The event is on standard error in the form E10. Standard output has no event. |
| AC11 | R18 | `ELIMS_LOG_OUTPUTS=file` and S03 to S06 set to a test path, 2048, 2, and 1. | The application starts and writes events. | The events go to the test path, and the logging capability uses the limits 2048 bytes, 2 files, and 1 day. |
| AC12 | R16, R17, R18, R25 | Each invalid case of F01, one at a time, including `ELIMS_LOG_FILE_MAX_FILES` equal to 1 [OQ25]. | The application starts. | The process stops with an exit status that is not 0. Standard error has one message that names the setting, the value, and the allowed values. No output starts. |
| AC13 | R14 | A configured process. | The application configures a second time with other outputs. | Only the second configuration applies [OQ11]. |
| AC14 | R14, R15 | An application that gives no level and no outputs, and no operator setting. | Code writes an `info` event. | The event is on standard error in the form E10 [OQ2]. |
| AC15 | R08 | A process configured with level `debug`. | Standard logging writes events with the level numbers 5, 15, 25, 35, and 45. | The levels are `debug`, `debug`, `info`, `warning`, and `error`. |
| AC16 | R11, R42 | The backend with a route `/items/{item_id}`. | A client requests `/items/42?token=abc123`. | The `http_request` event has `route` `/items/{item_id}`. No output contains `42` in a path or `token=abc123`. |
| AC17 | R12, R47 | A backend route that raises an exception with the message `mysql://app:S3cret-Test@db/app`. | A client calls the route. | One `request_failed` event has `error_type` and `request_id`. No output contains `S3cret-Test` or the URL. The response has status 500, the body `Internal server error`, and `X-Request-ID`. |
| AC18 | R13, R39 | The backend. | A client sends a request with the header `X-Request-ID: client-value`. | The response `X-Request-ID` is a new UUID version 4 text, not `client-value`. All events of the request carry the same value as `request_id`. |
| AC19 | R11 | The backend. | Requests return the statuses 200, 404, and 500. | The `http_request` events have the levels `info`, `warning`, and `error` [OQ12]. |
| AC20 | R06 | The backend container. | The server starts and a client sends a request. | The container output has no access event from the server. The server start event is a JSON event with `component` `uvicorn`. |
| AC21 | R06 | The `migrate` service. | Alembic runs `upgrade head`. | Each line of output from Alembic is a JSON event with `component` `alembic`. No line has the plain-text form of `alembic.ini`. |
| AC22 | R19, Q03 | Output `console`. | Code writes an event with two fields. | The line has the timestamp, the level text, the component, the message, and `key=value` for each field, in this order. |
| AC23 | R20 | Output `console`, standard error an interactive terminal, `NO_COLOR` not set. | Code writes one event at each level. | Each level text has a color, and each level has a different color. |
| AC24 | R21 | Outputs `json` and `file`, and in a second run `console` with standard error sent to a pipe. | Code writes events at each level, with a field value that contains the escape character. | No output contains an ANSI escape sequence. |
| AC25 | R22, Q03 | Output `console`, standard error an interactive terminal, `NO_COLOR=1`. | Code writes events. | No color is used. The level text is present in each line. |
| AC26 | R20, R21 | A terminal that cannot show color (manual check on a Windows console without color support). | Code writes events with output `console`. | No raw escape sequence is visible. The level text is present [OQ15]. |
| AC27 | R19 | Output `console`. | Code writes an event with a value that contains a line break and the text of a false event. | The event is one line. The line break is in escaped form [OQ9]. |
| AC28 | R23, R24 | No file setting. Then, in a second run, `ELIMS_LOG_OUTPUTS=json,file` and a test path. | Code writes events. | The first run creates no file. The second run writes each event as one JSON line in the test file and on standard output. |
| AC29 | R27 | Output `file` with the default limits. | Code writes more than 35 MiB of events. | At most 3 files exist: the path, `.1`, and `.2`. Each is at most 10485760 bytes. No event is split. |
| AC30 | R26 | S04 2048 and S05 2. | Code writes 10 KiB of events. | At most 2 files exist, each at most 2048 bytes. |
| AC31 | R28 | S06 7, a rotated file last changed 8 days ago, and a rotated file last changed 6 days ago. | The application starts. | The 8-day file is deleted. The 6-day file stays. |
| AC32 | R26 | S04 1024. | Code writes one event larger than 1024 bytes. | The file has a `log_event_too_large` event in its place [OQ5]. |
| AC33 | R23 | Linux, output `file`, a new test path. | The application starts and writes an event. | The new file is readable and writable by its owner only [OQ4]. |
| AC34 | R33, R34, R35 | All test outputs of this specification. | Each JSON event is read. | Each has `timestamp` in the form E02, `level` from L01, and `component` that is not empty. For the events of the frontend container, the form of FC07 applies [OQ21]. |
| AC35 | R36 | The ELIMS documentation. | A reviewer reads the event shape, and a test checks one backend event, one package event, and one frontend container event against it. | The documentation has the content of E11, and the three events match it. |
| AC36 | R36 | Output `json` and a scope with the context field `user_ref` equal to `a`. | Code writes an event with the named fields `level` equal to `x` and `user_ref` equal to `b`. | The event has `level` from L01, `field_level` `x`, and `user_ref` `b` [OQ7]. |
| AC37 | R48 | Output `json`. | Code writes a field whose value is an object whose text form contains `jane.doe@example.org`. | The field has its text form with the marker in place of the address. |
| AC38 | R37 | A scope with the context field `order_ref`. | The backend code, a package, and a standard logging logger each write an event in the scope, and one more event after the scope. | The three events in the scope carry `order_ref`. The event after the scope does not. |
| AC39 | R37 | An outer scope with `a=1` and an inner scope with `a=2` and `b=3`. | Code writes in the inner scope, then in the outer scope after the inner scope ends. | The first event has `a` 2 and `b` 3. The second has `a` 1 and no `b`. |
| AC40 | R38 | The backend. | 50 clients send requests at the same time, and each request makes a package write an event. | Each event carries the `request_id` of its own request only. |
| AC41 | R38 | A scope with `job_ref`. | The code starts an asynchronous task and a thread that the code starts itself in the scope, and each writes an event. | The task event carries `job_ref`. The thread event does not [OQ10, OQ23]. |
| AC42 | R40, R44, R45, R48, Q02 | Outputs `console`, `json`, and `file`, in two runs because of O04. Test secrets: `S3cret-Test-Pass`, `tok-123456`, and `key-abcdef`. | Code writes events with the fields `password`, `api_key`, `Authorization`, `Set-Cookie`, `database_url`, `private_key`, and `connection_string`, and the messages `Bearer tok-123456` and `mysql://app:S3cret-Test-Pass@db/app`. | No output contains a test secret. The marker is in each place. |
| AC43 | R41, R48, Q02 | The outputs of AC42. | Code writes events with the fields `email`, `first_name`, `last_name`, `full_name`, `username`, and `phone`, and the message `contact jane.doe@example.org`. | No output contains the test values. |
| AC44 | R42, R48, Q02 | The outputs of AC42. | Code writes events with the fields `body` and `query_string`, and the messages `GET /x?token=abc` and `see https://h.example/p?a=1`. | No output contains `token=abc` or `a=1`. The paths stay with `?[REDACTED]`. |
| AC45 | R43 | The default list. | Code writes the fields `API-Key`, `apikey`, `Api_Key`, `sql_query`, `token_count`, and `max_tokens`. | The first four have the marker. `token_count` and `max_tokens` keep their values. The documented list equals P01 [OQ20]. |
| AC46 | R48 | Output `json`. | Code writes the field `config` equal to `{"db": {"Password": "x"}, "items": [{"token": "y"}, "mail a@b.example"]}`. | `Password` and `token` have the marker. The email address in the array is replaced. |
| AC47 | R47 | A package that writes an `error` event with an exception whose message contains `tok-123456`. | The event is written. | The event has `error_type` and `traceback` with frames only. No output contains `tok-123456`, the message, or a source line [OQ6]. |
| AC48 | R49 | Output `json`. | Code writes a field whose text form fails, and a field nested 11 levels deep. | Both values are the marker. The rest of each event is written [OQ8]. |
| AC49 | R50 | A test that makes the check of a whole event fail. | Code writes that event at level `error`. | The output has one event with only `timestamp`, `level` `error`, `component`, and `event` `log_event_withheld`. |
| AC50 | R51 | Output `json`. | A package adds the protected name `badge_number`, then code writes `Badge-Number` equal to `B-77`. An event written before the addition has `badge_number` too. | The later event has the marker. The earlier event has the value. |
| AC51 | R52 | The public API and the settings. | A reviewer looks for an operation or setting that removes a default name or turns off protection, and a test configures again with no added names and level `debug`. | No such operation or setting exists. The default names still apply. |
| AC52 | R47 | A configured application. | An exception with the message `tok-123456` is not handled by any code. | One `critical` event in the form E12 is written. No output contains `tok-123456` [OQ6]. |
| AC53 | R54, R57, Q06 | Outputs `json` and `file`, and a test that makes each file write fail. | The backend handles a request. | The response is normal. The `json` output has the events. |
| AC54 | R55, Q06 | An output that does not accept data. | Code writes 100 events. | The code that writes the events completes. It does not wait for the output. |
| AC55 | R56 | The case of AC53. | 10 writes to the file fail. | Standard error has exactly one report line in the form F02. |
| AC56 | R30, R42 | The frontend container. | A client requests `/?q=secret-test`. | The container output has one JSON event with the keys of FC01, `path` `/`, and `level` `info`. No output contains `q=secret-test`. |
| AC57 | R41 | The frontend container. | A client sends a request with a user agent, a referrer, and a cookie. | The event contains no client address, user agent, referrer, or cookie [OQ16]. |
| AC58 | R39 | The development Docker stack. | A client requests `/api/` through the frontend container. | The frontend event has `request_id` equal to the `X-Request-ID` header of the response, and the backend event has the same value [OQ13]. |
| AC59 | R42 | The backend stopped. | A client requests `/api/x?token=abc` through the frontend container. | The frontend container writes one `http_request` event with `path` `/api/x`, `status` 502 or 504, and `level` `error`. No output contains `token=abc` or the client address [OQ13]. |
| AC60 | R29, Q07 | The development Docker stack started with a valid password and no manual step. | A client sends a request to the backend. | No more than 60 seconds later, a signed-in search in Grafana finds the `http_request` event by its `request_id`. |
| AC61 | R30, Q07 | The stack of AC60. | A client requests `/` from the frontend container. | No more than 60 seconds later, a signed-in search in Grafana finds the event with `component` `frontend`. |
| AC62 | R31 | The stack of AC60. | A request without sign-in asks Grafana for log events. A signed-in request asks for the same events. | The first request is refused. The second returns the events. |
| AC63 | R31 | `GRAFANA_ADMIN_PASSWORD` not set, then empty, then `change-me`. Then the variable not set and no profile. | The operator starts the stack. | With the profile, Grafana does not start, and the message names `GRAFANA_ADMIN_PASSWORD`. Without the profile, the stack starts [OQ14]. |
| AC64 | R31 | The stack of AC60. | A reviewer lists the published host ports. | The log store, the log collector, and the service that gives the collector access to Docker have no published port [OQ14]. |
| AC65 | R32 | Events from AC60 and AC61, and one backend `error` event. | The operator filters by `level` `error`, by `component` `frontend`, and by one `request_id`. | Each filter returns only the matching events. |
| AC66 | R61 | The stack of AC60. | A reviewer reads the retention setting of the log store. | It keeps events for 15 days and deletes each event no later than 16 days after its time. |
| AC67 | R29 | The stack of AC60. | MariaDB and Grafana write output. | Grafana has no events from `mariadb`, `prometheus`, `grafana`, the log store, or the log collector [OQ14]. |
| AC68 | R29 | The stack of AC60. | A signed-in operator opens Grafana. | The Prometheus data source and the dashboard "ELIMS backend overview" are present. |
| AC69 | R54 | The stack of AC60. | The log collector stops, clients send requests, and the collector starts again. | The responses are normal. The events of the stop period that Docker still holds appear in Grafana within 60 seconds after the collector starts again. |
| AC70 | R42 | The stack of AC60. | A collected service writes a line that is not JSON and contains `GET /x?token=abc`. | Grafana has a text event with `level` `unknown` and no `token=abc` [OQ17]. |
| AC71 | R58 | `elims-utils` after the change. | The existing tests of `utc_now` run. | They pass, and `utc_now` imports from `elims_utils`. |
| AC72 | R01, R10, R59 | The release that adds the logging capability. | A reviewer reads the version and the changelog. | The version is a minor increase. The changelog describes the capability. The release includes the backend change. |
| AC73 | R60 | An environment with `elims-utils` and no web framework. | Code imports `elims_utils` and writes an event. | The import and the event succeed. The package metadata lists no web framework. |
| AC74 | Q05 | `elims-utils` alone. | Its build, tests, and strict type checks run. | All pass. |
| AC75 | R53, Q04 | The documentation. | A reviewer reads it. | It contains each item of K07. |
| AC76 | Q01 | The test report. | A reviewer maps tests to requirements. | Each `Must` requirement of PRD-002 has at least one automated test, and coverage is at least 80%. |
| AC77 | R41, R42 | The frontend container started in the development Docker stack. | A client sends a request with a body of 2 MiB to `/api/x?token=abc`, and a second request for `/assets/missing.js`, a file that does not exist under `/assets/` [OQ26]. | The container writes two `http_request` events with the statuses 413 and 404, both at level `warning`. After start-up, standard error of the container has no line. No output contains `token=abc` or the client address [OQ18]. |
| AC78 | R41, R42 | The frontend container in the development Docker stack. | A client requests `/api/users/42/orders?x=1`, `/instruments/ABC-123/report`, `/jane.doe@example.org/profile`, `/jane.doe%40example.org/profile`, `/assets/app.js`, and `/`. | In Grafana, the `path` values are `/api/users/*`, `/instruments/ABC-123/*`, `/[REDACTED]/profile` for both email paths, `/assets/app.js`, and `/`. The `path` does not depend on the status of the response. The requests for `/instruments/ABC-123/report`, for the two email paths, and for `/` use the application fallback, so their events have the status 200 and the level `info`. No stored event contains `jane.doe@example.org`, `jane.doe%40example.org`, or `x=1`. The value `ABC-123` is stored. This is the known limit of FC06 [OQ19, OQ26]. |
| AC79 | R40, R41, R43, Q02 | Output `json`. | Code writes the fields `db_password`, `client_secret`, `user_email`, `access_token`, `phone_number`, `full_name`, `X-Api-Key`, and `token_count`. | The first seven have the marker. `token_count` keeps its value [OQ20]. |
| AC80 | R55, R56, R57, Q06 | An output that does not accept data, a second output that works, and the documented queue size. | Code writes more events than the queue size. | The code that writes the events completes without waiting. Some events are dropped. Standard error has exactly one line in the form F14. The second output has its events [OQ22]. |
| AC81 | R55 | A slow output that works. | Code writes 100 events, and the process ends normally. In a second run, the output never accepts data. | In the first run, all 100 events are in the output before the process exits. In the second run, the process exits no later than 5 seconds after its work ends [OQ22]. |
| AC82 | R38 | A synchronous backend route that writes an event in its body. | 20 clients call the route at the same time. | Each event carries the `request_id` of its own request only [OQ23]. |
| AC83 | R31 | The development Docker stack. | A test sends a call that creates a container and a call that deletes a container to the service that gives the collector access to Docker, from inside the stack network. Then it sends a call that lists containers. | Both change calls are refused, and the list of containers is unchanged. The list call succeeds. |

## Verification plan

- **Unit tests in `elims-utils`.** AC01, AC05 to AC15, AC22 to AC55 (except AC26), AC71, AC73, AC74, and AC79 to AC81 run in the package tests. Tests capture standard output, standard error, and files in a temporary directory.
- **Backend tests.** AC02, AC04, AC16 to AC21, AC40, AC53, and AC82 run in the backend tests through a test application.
- **Terminal tests.** AC23 and AC25 use a pseudo-terminal on Linux. AC26 is a manual check on Windows. The result is recorded as evidence.
- **Repository check.** AC07 runs in CI on each pull request.
- **Docker stack check.** AC56 to AC70, AC77, AC78, and AC83 run against the development Docker stack with the `observability` profile, in an integration job or a documented local procedure. The check signs in to Grafana with a test password from the environment, not from source control.
- **Sensitive values.** AC42 to AC47 and AC79 use only test values. The tests search all outputs for the test values (PRD-002-Q02).
- **Shared pattern values.** The unit tests of P04a to P04d and the checks AC70 and AC78 use one shared set of test values, so that the patterns in `elims-utils` and in the log collector give the same result.
- **Retention.** AC66 checks the setting. A 15-day wait is not part of the test.
- **Documentation.** The strict MkDocs builds for the repository and for `elims-utils` must pass. AC35 and AC75 are reviews.
- **Commands.** The required Python checks from `CLAUDE.md` apply: ruff check, ruff format check, mypy, and `pytest --cov`. `docs/operations/command-reference.md` and GitHub Actions are the authority.
- **Traceability.** Each test must name its acceptance criterion and PRD requirement.
- **Language.** The language of this specification is STE-assisted. It is not certified ASD-STE100.

## Architecture questions

These choices need `/architecture-shaper`. This specification does not decide them.

- AQ1. Which underlying logging library? The owner prefers structlog and does not want two libraries mixed (PRD-002 Q14).
- AQ2. Can `elims-utils` take a runtime dependency on that library and stay inside its package boundary (PRD-002 Q13)?
- AQ3. How does the logging capability connect the standard logging module (C05, C06) without changing a host configuration?
- AQ4. How is `component` found with no action by the caller (E05)?
- AQ5. How do outputs avoid making the caller wait (F03), and how are failures detected and reported once (F02)?
- AQ6. How are scopes isolated between asynchronous tasks and threads, and how does context reach the worker threads of the application framework (X04)?
- AQ7. How do the pattern rules (P04) work with an acceptable cost and few false matches?
- AQ8. How is an interactive terminal found, and how is color enabled or turned off on Windows (O05, O07)?
- AQ9. Which log store and log collector, how are they provisioned in `compose.yml` and `config/`, and how do they give G05 to G07 and G10?
- AQ10. How does the web server write FC01 to FC07, how does it write no error log events (FC04), and can it take `request_id` from the backend response (FC02)? ADR-006 proposes an answer.
- AQ11. How does the `observability` profile refuse a missing or default Grafana password without an effect on a start without the profile (G02)?
- AQ12. How does the repository check K01 work, and in which CI job?
- AQ13. How do Alembic (B06) and the backend server (B05) connect to the logging capability?
- AQ14. How does the log collector mask the lines of the frontend service (G09), and how does the service that gives it access to Docker refuse change calls (G11)?

## Dependencies

- PRD-002, approved.
- The underlying logging library (AQ1).
- A log store and a log collector for the development Docker stack (AQ9).
- The `observability` profile in `compose.yml` and the provisioning in `config/grafana/`.
- The backend and the frontend container images.
- Docker for the stack checks AC56 to AC70, AC77, AC78, and AC83.

## Open questions

The owner approved OQ1 to OQ17 on 2026-11-27 and the changed OQ13 and the new OQ18 on 2026-11-28. OQ10 changed in version 3. OQ19 to OQ25 are new in version 3. They came from the product review and from the owner's answers on 2026-11-28. The owner approved them on 2026-11-28 with the statement "approve OQ10 and OQ19 to OQ25". OQ26 is new in version 4. It came from the check of ADR-006 version 3 and from the owner's answers on 2026-11-28. The owner approved it on 2026-11-28 with the statement "approve OQ26". No question is open. Each one is a behavior that the PRD does not fix.

- OQ1. Without configuration, ELIMS packages give their protected events to the standard logging module and change nothing in it (C05, AC05). This protects a host application that is not ELIMS.
- OQ2. When the application gives no outputs, the built-in default is `console` (C02, S02, AC14).
- OQ3. `console` writes to standard error, and `json` writes to standard output. They cannot be selected together, so the two forms never mix on one stream (O01, O02, O04).
- OQ4. File output uses the JSON form E01. S05 counts the active file. New files are owner-only on Linux and macOS. One process uses one path (O03, O08, O12, O13).
- OQ5. An event larger than S04 is replaced in the file by `log_event_too_large` (O10, AC32).
- OQ6. An exception gives `error_type` and frames only. The message, source lines, and local values are never written. An exception that no code handles after configuration gives one `critical` event (E12, B08, F11).
- OQ7. A field with a reserved name is written as `field_<name>`. A named field wins over a context field with the same name (E07, E08, AC36).
- OQ8. Values deeper than 10 levels are replaced by the marker (P09, AC48).
- OQ9. Query strings are masked in all text, not only in named fields. Console output escapes control characters (P04, O06, AC27, AC44).
- OQ10. Asynchronous tasks started in a scope get its fields. Threads that code starts itself do not. Worker threads of the application framework do get them (X04, AC41, AC82, OQ23).
- OQ11. A second configuration replaces the first (C04, AC13).
- OQ12. Backend `http_request` levels follow the status, the same as the frontend container: `warning` from 400, `error` from 500. Today the backend uses `info` for all statuses (B02, AC19).
- OQ13. Frontend container events for `/api/` carry the backend `request_id`. The web server writes no error log events, because Nginx cannot remove the client address and the query string from its error lines. This replaces the earlier proposal to keep them without a query string. The owner chose this at architecture shaping on 2026-11-28 (FC02, FC04, AC58, AC59, AC77).
- OQ14. Grafana: events are searchable within 60 seconds; the collector reads only `backend`, `migrate`, and `frontend`; the log store and collector have no host port; the password check does not affect a start without the profile; events are deleted no later than 16 days after their time (G02, G04, G05, G07, G08).
- OQ15. Color must work in Windows Terminal, VS Code, and Linux and macOS ANSI terminals. Other terminals show no raw codes. Standard logging level numbers map as in L03. This answers PRD-002 Q10 (O07, L03, AC15, AC26).
- OQ16. Client addresses count as personal data, so the frontend container and the backend do not write them (FC03, AC57).
- OQ17. A collected line that is not JSON is kept as a text event with level `unknown`, and the pattern rules P04 apply to it before it is stored (G10, AC70).
- OQ18. Before the web server reads its configuration, it may write start-up lines on standard error. This limit comes from the web server. The collector keeps such lines as text events and applies the pattern rules (FC04, F13, G10, AC77). The owner approved this limit on 2026-11-28.
- OQ19. The `path` of a frontend event keeps at most two segments and ends in `/*` when the request path is longer. The collector also masks the parts in P04a to P04d in each frontend line. The residual risk is that an identifier or a name in the first two segments is stored, and that the container output of the frontend is not masked by the collector (FC06, G09, AC78).
- OQ20. A field is protected when its normalized name equals or ends with a protected name. This replaces the exact match. The default list has 31 names. Some harmless names are masked, for example `sql_query`. Some names stay open, for example `contact` (P01, P02, AC45, AC79).
- OQ21. Frontend events use millisecond precision. The timestamp has the form in E02 with a fraction of three digits followed by `000`, and `duration_ms` is a whole number (FC07, AC34).
- OQ22. Events that wait for a slow output are kept in a limited queue. When the queue is full, the logging capability drops the new event and reports it once. At normal exit it writes the queued events and waits at most 5 seconds (O17, O18, F14, AC80, AC81).
- OQ23. Worker threads that serve a request or a call in a scope get the context fields of the scope. Threads that code starts itself do not. This changes OQ10 (X04, B11, AC41, AC82).
- OQ24. In every environment, including production, the frontend container changes its log format and writes no error log. Operators must use the `http_request` events and their status (FC01, FC04).
- OQ25. `ELIMS_LOG_FILE_MAX_FILES` must be 2 or more, because the active file counts. The value 1 stops the process at start-up (S05, F01, AC12).
- OQ26. The frontend container logs the request path as the client sent it. The path is not decoded, so an email address can appear as `name%40example.org`. In frontend lines, P04a also replaces this form. The collector may attach `level` and `component` to a line as labels, because a label is not part of the stored line, and G09 allows only the replacements of P04 in the line. AC77 uses `/assets/missing.js` for the 404 case, because a path that does not exist elsewhere returns the application shell with the status 200 (P04a, G09, AC77, AC78).

## Approval

The approvals below are historical. On 2026-11-28, Fabien Meyer returned
SPEC-002 to `proposed` after PRD-002 was unfrozen and returned to Idea Shaper
under the small-PRD workflow. SPEC-002 requires a new approved source PRD,
Specification Shaper pass, and explicit human approval before it can be used
as a downstream gate.

- **Version 1, 2026-11-27.** Fabien Meyer approved it with the statement "approve OQ1 to OQ17, I approve SPEC-002".
- **Amendment, 2026-11-28.** Architecture shaping found that Nginx cannot write error lines without the client address and the query string. The owner chose to write no web server error log events. The amendment changes FC04, F13, AC59, AC77, OQ13, OQ18, AQ10, and the data and security text. It reopened the approval.
- **Version 2, 2026-11-28.** Fabien Meyer approved the amended specification with the statement "approve OQ13 and OQ18, I approve SPEC-002".
- **Revision, 2026-11-28 (version 3).** The product review found two blocking defects: the frontend `path` was not protected (FC06, G09), and the default protected names did not cover the PRD (P01, P02). The revision also changes the frontend precision (FC07), the worker threads (X04), the file minimum (S05), and the queue and exit behavior (O17, O18, F14). It adds the Docker access rule (G11) and the acceptance criteria AC78 to AC83. It splits B04, E12, O05, and P04 into one rule for each test, and replaces the vague wording in F03, F09, G06, and AC69. It reopened the approval.
- **Version 3, 2026-11-28.** Fabien Meyer approved the revised specification with the statement "approve OQ10 and OQ19 to OQ25, I approve SPEC-002".
- **Amendment, 2026-11-28 (version 4).** The check of ADR-006 version 3 found four points. G09 now allows only the replacements of P04 in a stored line and lets the collector attach labels. AC77 uses `/assets/missing.js` for the 404 case. AC78 states the status of the fallback paths and adds the `%40` path. P04a also replaces an email address written with `%40` in frontend lines (OQ26). This reopened the approval.
- **Version 4, 2026-11-28.** Fabien Meyer approved the amended specification with the statement "approve OQ26, I approve SPEC-002".

The historical approvals covered the corresponding versions of this
specification only. ADR-005, ADR-006, and the SPEC-002 assessment preserve
their decision history, but they must be reassessed against any successor
specification before reuse. No implementation is authorized.

## Implementation evidence

None. No implementation exists.

```yaml
context-report:
  input-files: 2
  input-bytes: 92418
  estimated-input-tokens: 23105
  output-bytes: 68262
  estimated-output-tokens: 17066
  exact-context-used: unavailable
```
