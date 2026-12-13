---
id: ADR-001
title: Logging architecture with host-owned output and a repository logging check
status: accepted
date: 2026-12-07
decision_makers: [Fabien Meyer]
related_prd: PRD-001
related_specifications: [SPEC-001]
related_change_brief: docs/product/changes/CHANGE-001/brief.md
policy_version: 1.5.0
workflow_profile: critical
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
---

## Context

SPEC-001 defines the logging rules LR-01 to LR-18e, correlation from the
frontend to the backend, the output of a process that fails, and a logging
check with a static part and a runtime part. The architecture must decide who
emits log events, who configures their output, where the shared host pipeline
lives, how a process starts and fails, and how the check is built.

Repository facts:

- `[EXTRACTED]` Only `elims-backend` depends on structlog
  (`backend/pyproject.toml`). `backend/app/logging.py` configures structlog
  with `PrintLoggerFactory` and a JSON renderer. It does not capture stdlib
  `logging` records.
- `[EXTRACTED]` No domain package has a logging dependency
  (`packages/*/pyproject.toml`). `docs/packages/architecture.md` states that
  packages "remain independent from application frameworks".
- `[EXTRACTED]` `elims-utils` has no runtime dependencies. `elims-com`
  depends on `elims-utils>=1.0,<2` (`packages/elims-com/pyproject.toml`).
- `[EXTRACTED]` `elims-cli` depends only on Typer.
- `[EXTRACTED]` uvicorn runs with `--no-access-log` (`backend/Dockerfile`).
  Alembic configures stdlib logging with `fileConfig`
  (`backend/app/alembic/env.py`). Both write plain text today.
- `[EXTRACTED]` The root pytest configuration runs `backend/tests`,
  `packages`, and `.claude/skills` in one session (`pyproject.toml`,
  `testpaths`). The CI `test` job runs it.
- `[EXTRACTED]` The backend already binds request context with structlog
  `contextvars` (`backend/app/logging.py`). CORS allows all request headers
  (`allow_headers=["*"]`, `backend/app/application.py`).
- `[EXTRACTED]` The `ci-ok` job in `.github/workflows/ci.yml` needs every
  other CI job and passes when each passed or was skipped. Its comment calls
  it "the single check to require in branch protection". This states the
  intent only.
- `[EXTRACTED]` The `main` ruleset (27844155) requires no status check:
  `gh api repos/FabienMeyer/elims/rules/branches/main` on 2026-12-06 returns
  `required_status_checks: []`. Today, no CI result blocks a manual merge.
- `[EXTRACTED]` The ELIMS frontend always calls the backend on the same origin
  through `/api`. `frontend/src/app/env.ts` fixes `VITE_API_URL` to `/api`,
  and `frontend/vite.config.ts` proxies `/api` in development. Production
  redirects HTTP to HTTPS (`compose.production.yml`, Traefik). Local ports
  bind to `127.0.0.1` (`compose.yml`).
- `[EXTRACTED]` In `.github/workflows/ci.yml`, the `test` job runs only when
  the `python` path filter matches. The filter does not match
  `docs/**/*.md`. `ci-ok` passes when a job was skipped.
- `[EXTRACTED]` The containers start third-party commands directly: `uvicorn`
  (`backend/Dockerfile`) and `alembic upgrade head` (`compose.yml`,
  `compose.production.yml`).
- `[EXTRACTED]` Failure text leaves these commands in ways that a logging
  handler or an exception hook alone does not control. Starlette sends the
  full traceback of a failed startup as text, and uvicorn logs it as a record
  message (`starlette/routing.py`, `uvicorn/lifespan/on.py`). uvicorn installs
  its own logging configuration unless `log_config` is `None`. The Alembic
  command prints `FAILED: <message>` and exits (`alembic/util/messaging.py`).
  Typer replaces `sys.excepthook` (`typer/main.py`).
- `[EXTRACTED]` When the port is in use, uvicorn logs the exception object and
  exits. The process then ends with `SystemExit` only (prototype, 2026-12-07).
- `[EXTRACTED]` `validate_production` in `backend/app/config.py` uses three
  settings. Its validation error has an empty location, so the error names no
  setting.
- `[EXTRACTED]` The backend settings also read `.env` (`env_file`,
  `backend/app/config.py`). The documented development start
  (`docs/operations/command-reference.md`) gets `ENVIRONMENT` from this file.
- `[EXTRACTED]` uvicorn logs each WebSocket handshake with the client address
  and the query string at `info`, also without an access log. No ELIMS code uses
  WebSockets.
- `[EXTRACTED]` The frontend retries each failed query once
  (`app-providers.tsx`, `retry: 1`). TanStack Query creates one abort signal
  for each fetch and gives it to each retry of that fetch
  (`@tanstack/query-core`, `query.ts`).
- `[EXTRACTED]` The backend tests use the `httpx2` client, which logs each
  request URL at `info`. `backend/tests/test_security.py` sends a query string
  through it. `httpx2` is only in the `dev` extra of the backend, and the
  production image installs no extra (`backend/Dockerfile`).
- `[EXTRACTED]` `backend/tests/conftest.py` runs migrations in the pytest
  process. They run `backend/app/alembic/env.py`, which calls `fileConfig`. By
  default, `fileConfig` replaces the root handlers and disables existing
  loggers.
- `[EXTRACTED]` SQLAlchemy sets its own logger to `warning` when no level is set
  (`sqlalchemy/log.py`). At `info`, it logs SQL statements and their parameters.
- `[INFERRED]` ruff has no API for project-specific lint rules, so it cannot
  carry the static check. Disproof: a ruff plugin mechanism in the pinned
  ruff version.

## Decision drivers and constraints

- Domain packages stay free of logging and framework dependencies.
- One owner per process output stream. A library must not configure output.
- The backend and the CLI must apply identical rules: component names,
  third-party records, correlation, stack frames, and JSON lines.
- The rules document and the check must not drift (SPEC-001 architecture
  question 6).
- No new external tool for the check. The frontend writes no log events yet.
- Each decision must be reversible without a data migration.
- The architecture must make every evidence type in the SPEC-001 contract
  observable.

## Considered alternatives

### Emission in packages (D1)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Stdlib `logging` in packages (chosen)** | No new dependency. Standard Python practice for libraries. Any host can route the records. | Hosts must bridge stdlib records into their pipeline. | High. Call sites use the standard API. |
| structlog in each package | One API everywhere. | Adds a dependency to each package. Breaks framework independence. | Low. Each call site changes. |
| Helper wrapper in a shared package | Can enforce fields at the call site. | A custom API that each package must learn and depend on. | Medium. |

### Location of the host pipeline (D2)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| Separate pipeline in each host | Smallest change. | The same rules exist twice and can drift. | High. |
| New package `elims-logging` | Clear boundary. One implementation. | One more package to build, release, and document. | Medium. |
| **`elims-utils` behind the optional extra `logging` (chosen by the owner)** | One implementation. No new package. Domain packages do not install structlog. | `elims-utils` gains an optional dependency and a module that only hosts use. | Medium. The module can move to its own package later. |
| `elims-utils` with structlog as a required dependency | One implementation. No extra. | structlog reaches `elims-com` and each later domain package. Conflicts with D1. | Medium. |

### Logging check (D3)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Python tool in `scripts/` with a pytest plugin (chosen)** | No new tool. Uses the existing root pytest session. Full control of output, so QE-03 can be met. | Custom code to maintain. TypeScript is not covered. | High. Repository tooling only. |
| Semgrep rules | Covers Python and TypeScript. | New external tool and rule language. Runtime part still needed. | High. |
| ruff rule | Already in CI. | Not possible without a plugin API. | Not applicable. |

### Merge gate for the logging check (D6)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Jobs in the `needs` list of `ci-ok`, and `ci-ok` required by the `main` ruleset (chosen)** | One ruleset setting covers all CI jobs, the logging check included. A revert removes the jobs and their `ci-ok` entries in one change. `ci-ok` stays, so the ruleset setting stays valid. | The owner must change the ruleset once. The check result is one of many `ci-ok` inputs. | High. |
| Separate required status check for the logging check | The check is visible on its own in the ruleset. | The owner must change the ruleset. A revert deletes the job, but the ruleset still waits for its status, so every later pull request is blocked until the owner removes the setting. Other CI jobs stay unenforced. | Low without a manual step. |

### Single source for the rules (D4)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Rule catalogue in code plus a consistency test (chosen)** | The document stays hand-written and readable. A test fails when a rule identifier is missing from the document. | The text of the document can differ from the catalogue in detail. Documentation review covers this. | High. |
| Rules page generated by a MkDocs hook | No drift. | Generated prose is harder to write in STE-assisted language. Couples the docs build to the check tool. | High. |

### Process start and failure (D7)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **ELIMS entry points that call the uvicorn and Alembic Python APIs (chosen)** | ELIMS code runs first, so it controls all output of a failure. One failure handler serves the backend, migrations, and the CLI. | The start commands of two containers change. | High. Restore the start commands. |
| Keep the `uvicorn` and `alembic` commands, and install an exception hook from the ELIMS code that they import | Smallest change. | Does not satisfy LR-18b: Alembic prints `FAILED:` and exits without an uncaught exception, and a failure before the import is not covered. | High. |
| A wrapper process that filters the output of the commands | No change in the commands. | Must interpret free text, must forward signals, and can pass forbidden data through. | Medium. |

## Decision

**D1. Packages emit with stdlib `logging`.** Each ELIMS package gets its
logger with `logging.getLogger(__name__)` and passes variable values as named
fields. A package never configures handlers, formatters, levels, or streams.

**D2. The host pipeline is in `elims-utils`, behind the optional extra
`logging`.** A module in `elims_utils` that `elims_utils/__init__.py` does not
import contains the host pipeline. The extra `elims-utils[logging]` adds
structlog. `elims-backend` and `elims-cli` depend on `elims-utils[logging]`.
Domain packages keep their dependency on `elims-utils` without the extra. The
host pipeline:

- captures all stdlib records of the process, third-party records included,
  and passes them through one structlog processor chain;
- uses `info` as the minimum level for third-party records, in tests and in
  production. It never lowers the level of a library that sets a stricter one.
  SQLAlchemy thus stays at `warning` and does not log SQL parameters;
- adds `timestamp` (ISO 8601, UTC) and `level`;
- derives `component` from the logger name: the top-level import name maps to
  the distribution name (`elims_com` to `elims-com`, `app` to
  `elims-backend`). A logger outside ELIMS gives `component` set to the host
  and a `logger` field with the library logger name (LR-17);
- writes a third-party record with `event` set to `library_record` and its
  text in `message`. At level `error` or `critical`, it removes the text (LR-17a),
  except in `development` and `test`. There it keeps the text and replaces the
  home folder path with `~` (LR-17b). An exception object as the record text
  also gives `error_type`;
- adds `correlation_id` from the request context when one is bound;
- renders an exception as `error_type` and stack frames (module or relative
  path, function, line), without the message or variable values (LR-11a to LR-11d).
  This is true in all environments;
- writes one JSON object per line in `production` to the stream that the
  host selects: standard output for the backend, standard error for the CLI.

The backend's own events (`http_request`, `request_failed`) also go through
this pipeline in this delivery, as SPEC-001 states. They therefore gain
`component` and `correlation_id`.

The development format is left to the sibling PRD for readable development
logs. Until then, the pipeline writes JSON in all environments.

**D3. The logging check is a repository tool in `scripts/`.** It contains:

- a **rule catalogue**: rule identifiers, finding class (blocking or
  report-only), forbidden field names, forbidden value patterns, and the
  LR-08a exceptions for IP address values: fields that start with
  `instrument_` or `server_`, unspecified addresses, and loopback addresses. LR-11c
  and LR-11d do not apply to the `message` field of a third-party record at level
  `error` or `critical` in `development` and `test` (LR-17b). LR-07 to LR-10 apply;
- a **static scanner** that reads the Python source of each ELIMS component
  and reports log calls with forbidden field names;
- a **pytest plugin** that installs the host pipeline for the root pytest
  session. Package code under test has no host, so the plugin acts as its
  host: stdlib records from package tests, backend tests, and CLI tests all
  become events. The plugin captures each event with the file and line of its
  log call. At the end of the session it evaluates each event against the
  catalogue. The host pipeline has one capture point that the plugin enables.
  When a host configures the pipeline again during a test, for example in
  `create_app`, the capture point stays enabled;
- one **report** that never contains a forbidden value (QE-03).

The runtime part runs in the existing CI `test` job, which runs the root
pytest session, so the tests run once. It runs when the `python` path filter
matches. A pull request that the filter does not match cannot add or change a
log call, so it causes no new runtime events. The CI job that runs only the
package tests does not run the runtime part.

The static part runs in its own CI job, the static-check job. This job runs on
every pull request, without a path filter. It contains the static scanner, the
D4 consistency test, and the guard tests for test-only libraries. It does not run the test suites. A pull request that
changes only the logging rules document therefore still runs the consistency
test.

**Isolation of planted forbidden events.** The tests of the logging check must
create forbidden events (SPEC-001 AC-07 to AC-11, AC-21, AC-26). These events
never pass through the shared capture point of the root pytest session:

- Unit tests of the evaluator give it synthetic events directly. They do not
  log through stdlib `logging` or the host pipeline.
- End-to-end tests of the pytest plugin and the static scanner run the check
  in a separate pytest subprocess (pytester) or on files in a temporary
  folder. The events and findings of the subprocess stay in the subprocess.
  The outer test only reads its result and report.
- The capture point has no function to pause, filter, or bypass the capture.
  Only the plugin enables it, at session start. Only a reviewed change to the
  check can change what a blocking rule permits (SPEC-001, Security and
  privacy).

**Test-only libraries.** SPEC-001 limits third-party records to libraries inside
an ELIMS process. Some libraries in the pytest process, for example the HTTP
client of the tests, are never inside one. The catalogue lists the logger names
of these test-only libraries, at first `httpx2` and `httpcore2`. At session
start, the plugin detaches these loggers from the root logger. Their records
then reach neither the pipeline output nor the evaluation. Two guard tests in
the static-check job prevent misuse of the list:

- A test fails when a listed library is an ELIMS component or a runtime
  dependency of `elims-backend` or `elims-cli`, direct or indirect, in `uv.lock`.
- A test fails when code of an ELIMS component gets a logger with a name other
  than `__name__`. ELIMS code thus cannot log under the name of a listed
  library.

**Capture integrity.** After each test, fixture teardown included, the plugin
verifies that the capture still works:

- the capture point is still connected to the root logger;
- no logger of an ELIMS component, uvicorn, Alembic, or SQLAlchemy is disabled
  or detached from the root logger;
- a probe record from a package logger name reaches the capture point.

If a verification fails, the plugin fails that test by name and restores the
capture. The check thus cannot pass after it loses events in this way.

**D4. The catalogue in code is the single source.** A test fails when an
identifier in the catalogue is missing from the logging rules document. The
finding class of each rule is a catalogue value. The change of LR-02 to LR-05
from report-only to blocking is a reviewed change to the catalogue.

**D5. Check exceptions use a trailing comment.** The syntax is
`# logging-check: ignore[LR-xx] reason: <text>` on the line of the log call.
The static scanner reads it. The pytest plugin applies it to events whose
log-call location is that line. A marker can name only report-only rules
(LR-02 to LR-05). A marker without a reason, or a marker that names a
blocking rule, is a blocking finding. A false blocking finding is corrected
in the rule catalogue (D4), not with a marker.

**D6. The logging check reaches the merge gate through `ci-ok`.** The
static-check job joins the `needs` list of `ci-ok`. Because it has no path
filter, `ci-ok` never treats it as skipped. The `test` job, which runs
the runtime part, is already in that list. The owner adds `ci-ok` to the
required status checks of the `main` ruleset (SPEC-001 AC-33). Agents must not
change the ruleset.

**D7. Each ELIMS process starts through an ELIMS entry point.** The backend
gets one entry point for the server and one for migrations. The `backend` and
`migrate` containers start them instead of the `uvicorn` and `alembic`
commands. The CLI already has an ELIMS entry point. Each entry point does these
steps in order:

1. It installs the failure handler. The handler uses only the Python standard
   library, so it also works when structlog or the host pipeline cannot load.
   It is in `elims-utils`, outside the `logging` extra. At first, it uses the
   `ENVIRONMENT` variable of the process.
2. The backend entry points read `ENVIRONMENT` from the same sources as the
   backend settings, `.env` included. This step reads no other setting, so an
   invalid setting cannot make it fail. The handler and the pipeline use the
   result.
3. It configures the host pipeline.
4. It calls the library through its Python API. uvicorn does not install its
   own logging configuration, its access log stays disabled, and its WebSocket
   support is off. Typer's exception display is off.

The failure handler applies unless `ENVIRONMENT` is `development` or `test`. It
turns an uncaught exception, or an exit of a library with a non-zero status,
into one failure event on the log
stream of the process, and it stops the process with a non-zero exit status.
`error_type` names the cause and not the exit (LR-18a):

- uvicorn consumes an exception of the application startup and only exits. The
  backend therefore gives that exception to the handler.
- When a library logs an exception and then exits, as uvicorn does for a port in
  use, the handler uses the last exception that the pipeline captured at level
  `error` or `critical`.

The handler adds `invalid_settings` for a failed settings validation (LR-18d). It
takes the names from the locations of the validation error. A validation rule
that uses more than one setting has no location, so `validate_production` adds
the names of the settings to its error.

In `development` and `test`, the handler writes no failure event. Python prints
the traceback, and the third-party records keep their text (LR-18e).

A CLI usage message is command output, and the handler does not change it.

Developers can still run the `uvicorn` and `alembic` commands directly in
development.

`backend/app/alembic/env.py` does not call `fileConfig` on any path: not in the
entry point, not in test fixtures, and not in direct `alembic` commands. When
the process has no host pipeline yet, `env.py` configures it.

### Routine boundaries (no separate decision)

- The backend correlation middleware extends the current `contextvars`
  binding. It validates `X-Correlation-ID` as SPEC-001 requires: only a
  version 4 UUID with the RFC 9562 variant is valid.
- The frontend API client creates one random version 4 UUID for each call that
  has no identifier yet. A caller can pass one value that all requests of one action share.
- A query gets one identifier for each fetch. The frontend associates it with
  the abort signal of the fetch, which all automatic retries share. A later
  fetch has a new signal and a new identifier (SPEC-001 AC-34).
- `crypto.randomUUID()` is available only in secure contexts: HTTPS or
  `localhost`. All current deployments are secure contexts (see Context). In
  another context, the client builds the version 4 UUID from
  `crypto.getRandomValues()`, which is available in all contexts.
- CORS needs no change. The ELIMS frontend is same-origin.
  `allow_headers=["*"]` already permits `X-Correlation-ID` for other browser
  clients from the configured origins (SPEC-001 AC-28). No client reads the
  response header from a browser, so `expose_headers` is not necessary.

## Consequences

### Positive

- Domain packages log with the standard Python API and stay free of logging
  dependencies.
- The backend and the CLI apply identical rules from one implementation.
- Container output becomes one stream of JSON lines, third-party records
  included.
- The check needs no new external tool, and its output is under ELIMS control.

### Negative

- `elims-utils` contains a host-only module. Its description ("shared utility
  functions for ELIMS packages") no longer covers all of its content.
- The next synchronized release (`docs/operations/releases.md`) needs a minor
  version, because `elims-utils` adds an extra, the host pipeline, and the failure
  handler. `elims-cli` gains a runtime dependency on it.
  `docs/packages/architecture.md` must describe the new content of `elims-utils`.
- In production, errors that a library logs lose their text, and a failed start
  shows no exception message. Diagnosis uses `error_type`, stack frames, and
  `invalid_settings`. Development and test show the full error.
- A feature that needs WebSockets must first change D7.
- The check is custom code that the team maintains. A new test library that logs
  forbidden data needs a reviewed entry in the list of test-only libraries.
- TypeScript is not covered by the static scanner. The frontend-diagnostics
  PRD must extend the check when the frontend starts to write log events.

### Risks

- A developer installs `elims-utils` without the extra and imports the host
  module. The import fails. Mitigation: the import error names the
  `elims-utils[logging]` extra.
- A domain package adds `elims-utils[logging]` by mistake. Mitigation: the
  wheel check or a dependency test rejects the extra outside the hosts.
- A test changes logging and restores it before the integrity verification. Its
  events can then be missed. Mitigation: code review.
- Pattern-based detection misses a credential or a person name. Mitigation:
  the reference sets (QE-01) and the security review.
- A third-party library writes directly to standard output or standard error
  without stdlib `logging`. The pipeline cannot capture it. D7 removes the
  known cases. Mitigation for others: operational validation of the production
  output, with a run that fails (AC-18, AC-25, AC-36).
- A running process writes plain text that does not go through the pipeline: an
  incorrect stdlib log call, an exception in a thread or in object cleanup, or a
  Python warning. The text can contain a secret. The owner accepted this risk on
  2026-12-07, until the sibling PRD "Safe, structured production logs" adds a
  control. The threat model (T-04) records the reasons and the reassessment
  conditions.
- A new uvicorn, Alembic, or Typer version changes how it reports a failure.
  Mitigation: the subprocess tests for AC-35 to AC-39 run in CI on each
  dependency update.

## Migration and compatibility

- No data or schema migration.
- The backend replaces `X-Request-ID` with `X-Correlation-ID` and
  `request_id` with `correlation_id` (SPEC-001). Only
  `backend/tests/test_security.py` uses the old names.
- uvicorn and Alembic records change from plain text to JSON log events on
  standard output. The uvicorn access log stays disabled.
- The backend's own events gain `component` and `correlation_id`. This
  overlaps with the sibling PRD for production logs, as SPEC-001 records.
- The start commands of the `backend` and `migrate` containers change (D7). The
  host, the port, and the `FORWARDED_ALLOW_IPS` behavior stay the same.
- The logging sections of `backend/alembic.ini` have no effect after the
  `fileConfig` call is removed (D7). Direct `alembic` commands write log events
  of the host pipeline.
- The domain packages keep their public APIs. Adding stdlib log calls does
  not change them.

## Failure containment, rollback, and recovery

- **Rollback:** the leaf changes of the delivery can be reverted one at a time,
  in reverse dependency order. A leaf that other leaves use is reverted after
  them. After a full revert, the backend returns to its earlier logging. Clients that send
  `X-Correlation-ID` keep working, because the backend ignores unknown
  request headers. A revert removes the static-check job and its entry in
  `ci-ok` together. `ci-ok` stays, so the ruleset setting stays valid and no
  required status waits for a removed job (SPEC-001 AC-31). No stored data
  changes.
- **Released package:** the release of `elims-utils` only adds the optional
  extra, the host pipeline module, and the failure handler. A revert removes the hosts' dependency on the
  extra. The published release stays and does not affect domain packages.
- **Rollback of D7:** roll back the backend image and the Compose file together.
  An earlier image has no ELIMS entry points, so a newer Compose file cannot
  start it. Failed processes then write plain text again.
- **Partial rollback of the check:** change a rule to report-only in the
  catalogue with a reviewed change.
- **Pipeline failure:** if the host pipeline cannot start, the process must
  fail at startup and not run with unconfigured output. A silent fallback to
  plain text would break LR-14. The failure handler of D7 does not need the
  pipeline, so it still writes the failure event.
- **Check failure:** if the check tool fails to run, its CI job fails, and the
  pull request cannot be merged (SPEC-001).

## Security and operations

- The [threat model](../../product/changes/CHANGE-001/threat-model.md) contains the
  assets, trust boundaries, threats, controls, and remaining risks.
- Forbidden data is controlled at three points: the check before merge, the
  pipeline rule that drops exception messages and variable values at run time,
  and the failure handler (D7). Plain text from a running process outside the
  pipeline is not controlled (accepted risk T-04).
- `X-Correlation-ID` validation (strict UUID) prevents log injection.
- The correlation identifier is not used for authentication or authorization.
- Operations receive JSON lines on standard output from the backend and the
  `migrate` container. Docker `json-file` rotation does not change.
- The logging check reaches the merge gate through `ci-ok`. The owner must
  add `ci-ok` to the required status checks of the `main` ruleset. Until then,
  a manual merge is not blocked. Before that step, the owner must add the
  `RELEASE_PLEASE_TOKEN` secret, so that CI runs on release pull requests.

## Observability

- Every backend event, third-party records included, carries `component`.
  Request events carry `correlation_id`.
- Errors carry `error_type` and stack frames, so a developer can find the
  failure location without the message.
- The check report lists active check exceptions, so reviewers can see each
  suppressed finding.
- Prometheus metrics do not change.

## Evidence-contract coverage

| Required evidence | Architectural support or constraint | Verification boundary |
| --- | --- | --- |
| Focused tests | D2 pipeline in one module; D3 catalogue, scanner, and plugin as testable units; D5 marker parsing; D7 entry points that a test can start as a subprocess. | Root pytest session; CLI tests; Vitest |
| Regression tests | Existing backend tests run with the new pipeline. The rename touches one test. | Backend test suite, SQLite and MariaDB jobs |
| System validation | Frontend header and backend middleware share one correlation identifier. | Docker Compose stack as the CI `stack` job starts it |
| Browser validation | Frontend API client sends the header from the production bundle. | Playwright with a mocked API (AC-13, AC-34); Compose stack with a browser (AC-15) |
| Security review | D3 report without values; D2 exception rendering; D7 failure output; header validation; the threat model. | Logging check output; backend tests; threat model |
| Rollback validation | Leaf changes are revertible in reverse dependency order. A revert removes the job with its `ci-ok` entry, and `ci-ok` stays (D6). Header is optional for the backend. | Revert branch for each leaf: backend tests and CI run (AC-31) |
| Operational validation | D2 and D7 make all container output JSON lines, also when a process fails. D6 puts the check behind `ci-ok`, which the `main` ruleset requires. | `compose.production.yml` (`backend`, `migrate`); `ci-ok` on a pull request; ruleset read (AC-33) |
| Documentation review | D4 consistency test links the rules document to the catalogue. It runs on every pull request in the static-check job. | Strict MkDocs build; documentation review; static-check job |
| Human acceptance | All decisions are observable at the boundaries above. | Candidate commit |

Migration and performance validation are not required by the contract. This
decision does not change stored data or set a performance threshold.

## Verification

- Each SPEC-001 acceptance criterion maps to a boundary in the coverage table.
- D1 and D2: a test confirms that no domain package depends on
  `elims-utils[logging]` or structlog.
- D2: tests confirm component derivation, third-party records, frame
  rendering, and stream selection for the backend and the CLI.
- D3 and D4: the reference sets (AC-07, AC-24) and the consistency test.
- D3 isolation: the tests for AC-07 to AC-11, AC-21, and AC-26 pass while the
  root pytest session reports no blocking finding from them.
- D3 test-only libraries: the query-string test in
  `backend/tests/test_security.py` causes no finding. The guard tests fail for a
  list that contains a runtime dependency or an ELIMS component.
- D3 capture integrity: in a pytest subprocess, a test that calls `fileConfig`
  fails by name, and a forbidden package event after it is still reported.
- D2 levels: a test confirms that SQLAlchemy does not log SQL parameters.
- D3 and D6 trigger: a pull request that changes only the logging rules
  document runs the static-check job and its consistency test.
- D2 failure containment: a focused test shows that a host process stops at
  startup when the pipeline cannot start, and that it writes one failure event.
  The issue plan adds it as an acceptance check.
- D5: AC-22, AC-23, and AC-26.
- D6: AC-20, AC-31, and AC-33.
- D7: AC-35 to AC-39. A test also confirms that the backend entry point starts
  uvicorn without WebSocket support.
- Frontend retries: AC-34.

## Approval

The frontmatter records the approval state. Fabien Meyer accepted earlier
versions on 2026-12-06 and 2026-12-07, and reopened the ADR after each product
review that found required changes. The `date` field is the date of the last
revision.

## Related documents

- [PRD-001](../../product/requirements/approved/PRD-001-logging-rules.md)
- SPEC-001: `docs/specifications/approved/SPEC-001-logging-rules.md`
- [CHANGE-001 brief](../../product/changes/CHANGE-001/brief.md)
- [CHANGE-001 threat model](../../product/changes/CHANGE-001/threat-model.md)
- [Packages architecture](../../packages/architecture.md)

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 21
  input-bytes: 77720
  estimated-input-tokens: 19430
  output-bytes: 33136
  estimated-output-tokens: 8284
  exact-context-used: unavailable
```
