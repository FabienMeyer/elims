# Backend review checklist

Apply this rule only when the diff changes backend Python: FastAPI routes,
dependencies, services, SQLModel models, database access, Alembic migrations,
or backend configuration. It adds stack-specific checks to the general review.
It does not replace the review priorities, the materiality threshold, or the
severity scale of the calling skill.

Each check names a defect class. Report a finding only when the diff or the
code that it calls shows the defect. Cite the file and line. Do not report a
check as a finding because the change does not use the feature.

Ruff and mypy already enforce style, imports, and type hints. Do not repeat
their findings.

## FastAPI routes and dependencies

- Routes stay thin. Use-case behavior belongs in a service or a domain
  package. A route that builds queries, commits transactions, or holds
  business rules is a finding.
- A business route under `/api/v1` must depend on
  `require_application_access`. A route without it is at least `high`.
- Every route that returns data declares a `response_model` or a typed return
  annotation. A response must not expose an internal field, such as a password
  hash, a token, a secret, an internal identifier that the specification does
  not publish, or audit data.
- Write endpoints validate their input through a Pydantic or SQLModel schema.
  A route must not accept a raw `dict` or `Request.json()` for business data.
- Error responses use `HTTPException` or a registered exception handler with a
  stable status code. A `401` means the caller is not authenticated. A `403`
  means the caller is authenticated but not authorized.
- List endpoints have a bounded page size and a deterministic order, such as
  `.order_by(Model.id)`. An unbounded list on a growing table is a finding.

## Async correctness

- An `async def` route, dependency, or service must not call blocking I/O:
  synchronous database drivers, `requests`, `time.sleep`, blocking file I/O
  on large files, or a blocking instrument driver. Use the async API, or move
  the call to `def` or `run_in_threadpool`.
- An outbound HTTP or instrument call has an explicit timeout.
- A created task, client, or connection is closed or awaited. Look for
  `asyncio.create_task` without a kept reference and clients created per
  request without a context manager.

## Database sessions and queries

- A route gets its session from `get_session` through `Depends`. Code must not
  create an engine or a session inline in a handler or a service.
- Queries use SQLModel or SQLAlchemy expressions, or `text()` with bound
  parameters. An f-string, `%`, or `+` that puts a value into SQL is
  `critical`.
- Relationship access in async code is loaded explicitly, for example with
  `selectinload`. A lazy load in async code fails at run time with
  `MissingGreenlet`, and a load inside a loop is an N+1 query.
- A transaction covers one unit of work and stays short. It must not hold
  locks while it waits for an external API, an instrument, or user input.
- Code that reads an object after `commit()` must account for expiry, either
  through `refresh()` or the session's `expire_on_commit` setting.
- A query on an interactive path filters on indexed columns. When a change
  adds such a query on a large table, the evidence includes the index or an
  `EXPLAIN` result.

## MariaDB schema and Alembic migrations

- Alembic owns every schema change. A schema change outside a migration is
  `high`.
- MariaDB does not run DDL inside a transaction. A failed multi-step migration
  leaves a partial schema. Prefer one structural change for each migration,
  and check that `downgrade()` reverses `upgrade()`.
- A migration that drops or narrows a column, or rewrites a large table, needs
  a stated data and rollback plan in the approved artifacts.
- Text columns use `utf8mb4`. Money and exact quantities use `DECIMAL`, not
  `FLOAT`. `DATETIME` has no time zone: the application stores UTC.
- A foreign key, a unique rule, or a `NOT NULL` rule that the specification
  requires is enforced in the schema, not only in Python.

## Configuration, secrets, and logging

- Settings come from `pydantic-settings`. A secret uses `SecretStr` or an
  equivalent type and has no real default value.
- Code, tests, fixtures, and logs must not contain a credential, a token, or
  private request data. A log line must not print a full request body, a
  header that carries credentials, or a settings object.
- CORS must not combine `allow_credentials=True` with a wildcard origin.

## Tests

- A test that replaces a dependency overrides the exact callable that the
  route depends on. An override of a different object leaves the real
  dependency in place and the test proves nothing.
- Database tests isolate state between tests and do not depend on test order.
- Each new failure path in the approved behavior has a negative test: invalid
  input, missing authorization, a missing record, or a conflict.

## Provenance

This checklist adapts review points from the `fastapi-reviewer` agent and the
`fastapi-patterns` and `mysql-patterns` skills of
[everything-claude-code](https://github.com/affaan-m/everything-claude-code)
(MIT License, Copyright (c) 2026 Affaan Mustafa), at commit `4adeee6`. The text
is rewritten for the ELIMS stack and rules.
