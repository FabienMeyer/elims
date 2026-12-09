---
id: ADR-002
title: Record operations in elims-database with random state values and controlled field types
status: accepted
date: 2026-12-07
decision_makers: [Fabien Meyer]
related_prd: PRD-002
related_specifications: [SPEC-002]
related_change_brief: docs/product/changes/CHANGE-002/brief.md
policy_version: 1.6.0
workflow_profile: critical
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
---

## Context

SPEC-002 defines five record operations that must have the same behavior on
MariaDB and SQLite. The architecture must decide where the operations live, how
a caller controls a transaction, how a conflict is found, what identifies a
record, and how the two databases give the same results.

An ADR is necessary. These decisions set the persistence strategy for all later
record types, cross a component boundary, and are costly to change after
records exist.

### Repository facts

- `[EXTRACTED]` `packages/elims-database` supplies `Database`, which owns one
  asynchronous engine and a session factory. Its documentation states that it
  owns only this lifecycle, and that the consuming application owns transaction
  boundaries and migrations.
- `[EXTRACTED]` `backend/app/db.py` supplies one session for each request. No
  business route uses it.
- `[EXTRACTED]` `backend/app/alembic/env.py` reads the same settings as the
  backend. It knows two asynchronous URL forms: `mysql+aiomysql` and
  `sqlite+aiosqlite`.
- `[EXTRACTED]` `compose.yml` publishes no MariaDB port.
  `compose.production.yml` uses an external MariaDB.
- `[EXTRACTED]` ADR-001 keeps the SQLAlchemy logger at `warning`, so that it
  does not log SQL parameters.

### Experiment

On 2026-12-06 and 2026-12-07, experiments compared both databases. They
used MariaDB 11.8 (image `mariadb:11.8`), SQLite 3.49.1, SQLAlchemy 2.1.9,
SQLModel 0.0.50, aiomysql 0.3.2, and aiosqlite 0.22.1. All results are
`[EXTRACTED]`.

| Subject | Result with default settings | Result with the decision below |
| --- | --- | --- |
| Text equality | MariaDB treats `AB-1`, `ab-1`, `ÁB-1`, and `AB-1` plus a space as equal. SQLite does not. With the collation `utf8mb4_bin`, MariaDB still ignores the trailing space. | With `utf8mb4_nopad_bin`, all are different on both databases (D5). |
| Floating-point numbers | MariaDB stored 1/3 as `0.333333` and did not find `0.1` by equality. | No loss on both databases (D5). |
| Date-times | MariaDB removed the microseconds. Both databases lost the time zone. | No loss on both databases (D5). |
| Decimal numbers | SQLite changed a number with 29 digits. | No loss on both databases (D5). |
| Large integers and long text | MariaDB refused them. SQLite accepted them. | Validation refuses them before they reach a database (D5). |
| Identifier of a removed record | SQLite used it again. MariaDB did not. | Not used again on both databases (D4). |
| Identifier 0 | MariaDB replaced it. SQLite stored it. | Validation refuses it (D4). |
| Record that another caller changed or removed during the transaction | MariaDB 11.8 gave the general error 1020. | With `READ COMMITTED`, a locking read shows the current record or no record (D3). |
| Ignored failure, then a store, with a plain session | Both databases stored the first half of the transaction. | The transaction block stores nothing (D2). |
| Error messages | Duplicate-value errors contained the value. Connection errors contained the host or the user. | Failure reports do not use these messages (D6). |
| 20 concurrent callers that increase one counter, with a version guard | Not applicable | The counter was 20 on both databases (D3). |
| Guarded write that finds no record, followed by a second read | Not applicable | The second read showed on both databases if the record was removed or changed (D3). |
| Values of the wrong kind in a search | MariaDB converted them. Identifier `1 OR 1=1` matched record 1. The number 0 in a text field matched the text `abc`. The text `abc` in a number field matched the number 0. SQLite found no record. | Strict validation refuses them before they reach a database (D5). |
| Values of the wrong kind in a record | The default validation of SQLModel converts them. Its strict mode refuses them, but accepts an integer for a floating-point field. | The field types also refuse that integer (D5). |
| Connection that ends during a store, on MariaDB | The caller got the same error, 2013, when all records were stored and when none was stored. | The failure identifies an unknown result (D6). |
| Caller that is cancelled during a store, on MariaDB | All records were stored in 2 of 2 runs. The connection returned to the pool. | SPEC-002 defines this result as unknown. |
| Caller that uses the state value of a change that was rolled back | With a version number, both databases accepted it. The stored change of another caller was lost. | With a random value, both databases gave a conflict (D3). |
| Interrupted transaction that MariaDB has not ended yet | A normal read showed the old value, also when MariaDB stored the transaction later. | A second change with the old state value waited. It gave a conflict when the first change was stored, and succeeded when it was not (D3). |
| Negative zero in a unique decimal field | SQLite text with the sign treats it as different from zero. MariaDB does not. | Without the sign, both databases treat it as equal to zero (D5). |

The right column for D2, D5 validation, and D6 states the design. The delivery
must prove it with the tests in "Verification". The experiment scripts are not
kept, because these tests replace them.

## Decision drivers and constraints

- No silent loss of laboratory data: precision, concurrent changes, and partial
  transactions (PR-07, PR-08, BR-20).
- A test on SQLite must predict the result on MariaDB (PR-11).
- Safe behavior must not depend on each caller.
- Failure reports must not contain values (QE-05).
- Packages stay independent from FastAPI.
- Alembic owns the schema. This delivery adds no migration.
- The capability must use asynchronous SQLModel (PRD-002 constraint).
- The existing public API of `elims-database` must not change.

## Considered alternatives

### Location (D1)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **`elims-database` (selected)** | All components can use it. It is beside the engine that it needs. | The responsibility of the package becomes larger. | Medium. It is a published API. |
| Backend | No published API. | Packages cannot use it. | High |
| New package | Keeps `elims-database` small. | One more package to release and maintain, with one dependency. | Medium |
| Third-party CRUD library | Less code to write. | A new dependency. ELIMS must still add its conflict, failure, and field rules. `[INFERRED]` from SPEC-002; no library was tested. | Medium |

### Transaction control (D2)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Transaction block (selected)** | It is safe by default. The caller still selects which operations belong together. | One more concept to learn. | Medium |
| Plain session that the caller stores | No new concept. | The experiment stored half of a failed transaction. Each caller must prevent this. | Medium |
| Each operation stores its own result | The simplest for the caller. | It does not obey PR-07. | Medium |

### Conflict detection (D3)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Random value for each change (selected)** | No two states have the same value, also after a rollback. A caller can recognize its own change. | Each record type has one more column. The value does not show the order or the number of changes. | Low after records exist |
| Version number | Short. It shows the number of changes. | A change that was rolled back and a later change of another caller get the same number. The later change can be lost (product review, R-1). | Low after records exist |
| Time of the last change | Also useful to people. | Two changes can have the same time. | Low after records exist |
| Lock while a caller edits | No conflict occurs. | It blocks other callers for as long as the edit continues. | Medium |

### Identifier (D4)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Whole number from the database (selected)** | Short. A list is in order of creation when the database assigns the numbers. | A person can guess other numbers. | Low after records exist |
| Whole number that the caller can also give | A later batch import can keep its own numbers. | A number can be used again after a removal. A caller with old data can then remove the wrong record (product review, F-2). | Low after records exist |
| UUID | Difficult to guess. | Long and difficult to read. Random values are not in order of creation. | Low after records exist |

### Same results on both databases (D5)

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| **Field types from ELIMS, with an automatic check (selected)** | An incorrect record type cannot be used. | A new kind of field needs work before use. | Medium |
| Written guidance | No code. | One forgotten setting loses precision without a warning. | High |
| MariaDB for all tests | No difference exists. | It does not obey the owner decision to use SQLite in tests. | High |

## Decision

### D1: `elims-database` owns the record operations

`elims-database` owns the operations, the transaction block, the base record,
the field types, and the named failures. Domain code owns its record types. The
backend owns its settings, migrations, and authorization.

The operations are one generic class for each record type, as in the proof of
concept. The class holds no engine, session, or other state between calls.

### D2: A transaction block controls what is stored

- `Database` gives the caller a transaction block. Each operation needs one.
- When the block ends normally, it stores all its operations. When it ends
  because of an error or a cancellation, it stores nothing.
- A conflict, constraint violation, or database failure rolls the transaction
  back at once. If the caller ignores it, each later operation and the end of
  the block raise the same named failure.
- Not found and a validation failure do not stop the transaction.
- The records that operations return are not connected to the database. A
  change to such an object in memory stores nothing. Thus a caller cannot go
  around validation or the state value.
- When the block stores its operations, an interruption gives an unknown result,
  as SPEC-002 defines. The block never tries a store again. It does not delay a
  cancellation.
- In the backend, a service uses the block, so that data is stored before the
  route sends its response. The existing request session stays available but is
  not for record operations.

### D3: A random state value finds conflicts

- Each record has a state value: a random 128-bit value from a cryptographically
  secure source, stored as 32 hexadecimal characters. The text rules of D5 apply
  to it.
- Each creation and each change makes a new state value. A second attempt makes
  another one. Thus a value from a transaction that was not stored never matches
  a stored record.
- A change or a removal reads the current record with a lock where the database
  has row locks. It then makes the checks in the order that SPEC-002 gives.
- The database command itself also requires the identifier and the state value.
  This guard is necessary on SQLite, which has no row locks. When the guard
  finds no record, a second read in the same transaction selects the result: not
  found when the record does not exist, or else a conflict.
- `Database` uses `READ COMMITTED` isolation for MariaDB. This setting applies
  to all connections of `Database`. Alembic has its own connections, which do
  not change.

### D4: Only the database assigns whole-number identifiers

- The identifier is a 64-bit whole number of 1 or more. The database always
  assigns it. A caller cannot give one.
- The database must never assign the identifier of a removed record again. On
  SQLite, this needs the explicit automatic-increment setting, which the base
  record supplies. MariaDB does it by default.
- A record type cannot have an identifier of a different kind.

### D5: ELIMS supplies and enforces the field types

The base record supplies the identifier and the state value. Each other
field must use one of these field types. Each can be optional or unique.

| Kind | MariaDB | SQLite | Validation |
| --- | --- | --- | --- |
| Text | `VARCHAR(n)`, `utf8mb4_nopad_bin` | Text | A maximum length is mandatory. |
| Integer | `BIGINT` | Integer | 64-bit range |
| Decimal number | `DECIMAL(p, s)` | Text with a fixed scale and no negative zero | Number of digits and scale |
| Floating-point number | `DOUBLE` | Real | Finite numbers only |
| Truth value | `BOOL` | Integer | True or false |
| Date-time | `DATETIME(6)` | Text | A time zone is mandatory. The value is stored in UTC. |
| Reference | `BIGINT` foreign key | Integer foreign key | Identifier rules |

- Validation is strict. It examines identifiers, state values, field values, and
  search values before they reach a database. It does not convert a value from
  one kind to another.
- The record operations refuse a record type that does not use the base record
  and these field types. The refusal occurs when the program loads, not when a
  user stores data.
- The collation is a part of the column, not of the server. Thus the
  configuration of an external MariaDB does not change text equality.
- `Database` turns on reference checks for each SQLite connection.

### D6: Named failures contain only safe information

- Each named failure is a separate exception type with one common base type.
- A failure contains the record type, the field or constraint name when it is
  known, and the numeric error code of the database when there is one. Codes
  classify errors. Message texts do not.
- A failure does not contain or refer to the original error.
- MariaDB reports a failed check rule (4025) as an operational error. It must
  become a constraint violation, as it does on SQLite.
- An unknown result is a special type of database failure. During a store, each
  failure without a reply from the database is an unknown result. When the
  database replies with an error, nothing is stored, and the normal named
  failures apply.

### D7: The URL form identifies the database

- `mysql+aiomysql` identifies MariaDB. `sqlite+aiosqlite` identifies SQLite.
  All other forms are refused.
- The rule is in the backend settings. Alembic reads the same settings and thus
  obeys the same rule.

### Routine boundaries (no separate decision)

- `compose.yml` publishes the MariaDB port on `127.0.0.1`, as it already does
  for the backend. `compose.production.yml` does not change.
- The MariaDB job in continuous integration also runs the `elims-database`
  tests.
- The names in the public API are an implementation detail.

### Answers to the architecture questions of SPEC-002

| Question | Answer |
| --- | --- |
| 1. State value | D3 |
| 2. Identifiers | D4 |
| 3. Text comparison | D5 |
| 4. Equal values | D5 |
| 5. References on SQLite | D5 |
| 6. Transactions and request sessions | D2 |
| 7. Errors without values | D6 |
| 8. MariaDB configurations | D7 |
| 9. Ownership | D1 |

## Consequences

### Positive

- The safe behavior is the default. A caller cannot turn it off by accident.
- A record type that can lose precision cannot be used.
- Later record types, such as assets, get these rules without more work.

### Negative

- Each record type has a state-value column and must use the ELIMS field types.
- A new kind of field, for example a date, a list, or JSON, needs an addition to
  `elims-database` and tests on both databases.
- Two reads in one transaction can give different results, if another caller
  stores a change between them.
- A caller must handle an unknown result. It must check before it tries again.
- Callers must convert values, for example from a web form, before they use an
  operation.
- A batch import cannot keep the identifiers of its source.
- It is more difficult to find the cause of a database failure, because the
  original error is not available.
- `elims-database` has a larger public API to keep compatible.

### Risks

| Risk | Mitigation |
| --- | --- |
| A migration creates a column that does not have the collation or type of its field. `alembic check` is not a proven check of collation. | The first delivery that adds a record type must compare the migrated MariaDB columns with the field types. No record type exists in this delivery. |
| A guessed identifier gives access to a record. | Each caller does its own authorization. Production business routes stay closed. See the threat model, T-06. |
| `[UNVERIFIED]` The external production MariaDB permits writes with `READ COMMITTED`. A server with statement-based binary logs refuses them. | Owner: Fabien Meyer. Verify the `binlog_format` setting of the production server before the first feature stores production data. If the claim is false, writes fail and store nothing. No feature in this delivery stores production data, so the claim does not block this decision. |

## Migration and compatibility

- There is no schema change, no data change, and no migration.
- The public API of `elims-database` gets additions only. The release is a new
  minor version.
- The isolation level of `Database` changes on MariaDB. The only current use is
  the readiness check, which makes one read.
- `Database` turns on reference checks on SQLite for all its users, not only for
  record operations. No current table has a reference.
- Development without a MariaDB configuration stops. The command reference, the
  configuration guide, and the changelog must tell developers what to do.
- The architecture page of `elims-database` must describe its new
  responsibility.

## Failure containment, rollback, and recovery

- **Containment:** a failed operation affects only its own transaction. An
  incorrect record type stops the program when it loads.
- **Recovery after an unknown result:** the caller first reads the records. If
  a record has the state value that the caller got from its own creation or
  change, the complete transaction was stored. Any other result is not proof,
  because the database can still be ending the transaction, or another caller
  can have changed the record. Then:
  - for a change or a removal, the caller can safely try again with the state
    value that it had **before** the transaction. If the first attempt was
    stored, the second gives a conflict or not found;
  - for a creation, a unique field prevents a second record. Without a unique
    field, a small risk of a second record remains (threat model, T-17).

  The usage guide must show this procedure.
- **Rollback of the application:** return to the previous release. No database
  step is necessary, because this delivery changes no schema and no data.
- **Rollback of the package:** a version on PyPI cannot be replaced. Yank the
  defective version, then release a corrected version.
- **Rollback of the development stack:** return to the previous `compose.yml`
  and start the stack again. The MariaDB data volume stays.
- **Recovery of removed records:** only from a database backup. The operator of
  the external MariaDB owns the backups.
- **Limit:** this rollback plan is valid while no record type exists. Each later
  delivery that adds a record type must have its own plan.

## Security and operations

The threat model is in `docs/product/changes/CHANGE-002/threat-model.md`. The
main controls are:

- field names come from the record type, and values are always bound
  parameters;
- failures contain no values and no database URL (D6);
- the database port is on the loopback address only, in development only;
- no new dependency and no new credential.

Operators need one new fact: MariaDB must permit `READ COMMITTED` writes.

## Observability

- The record operations write no log events. The caller decides what to log,
  with the rules of SPEC-001.
- The numeric error code in a failure lets an operator search for the cause
  without values.
- The existing readiness check continues to report a database that is not
  available.

## Evidence-contract coverage

| Required evidence | Architectural support or constraint | Verification boundary |
| --- | --- | --- |
| Focused tests | D1 keeps the operations in one package without FastAPI. D5 and D6 can be tested alone. | `elims-database` tests on SQLite and MariaDB; backend settings tests |
| Regression tests | The existing API stays. The existing backend tests run without change, except for database settings. | Root pytest session; MariaDB job |
| System validation | D2 and D3 operate on a real MariaDB. | Development stack; concurrent callers on MariaDB |
| Security review | Threat model; D6; bound parameters; loopback port. | Threat model, failure-report tests, `compose.yml` |
| Rollback validation | No schema or data change. | Previous release on the same development database |
| Operational validation | D7 stops an incorrect configuration at start. The loopback port supports host commands. | Backend and Alembic processes; development stack |
| Documentation review | D1 to D7 give the content of the usage guide. | Strict MkDocs builds; documentation review |
| Human acceptance | All decisions are observable at the boundaries above. | Candidate commit |

Browser, migration, performance, and hardware validation are not required by
the contract.

## Verification

- **D2:** a test ignores each fatal failure and shows that nothing is stored and
  that the block raises the failure. A test changes a returned record in memory
  and shows that nothing is stored.
- **D3:** tests with two transactions, on both databases, for a change and for a
  removal by another caller. A removal gives not found, and a change gives a
  conflict, on both databases. A test reads the isolation level on MariaDB. On
  both databases, caller A changes a record and rolls back, caller B changes and
  stores it, and A tries again with its value that was not stored. A must get a
  conflict, and the change of B must stay. The same test starts with a creation
  that A rolls back. On MariaDB, a test tries again while the interrupted
  transaction is still open.
- **D4:** a test removes the newest record, creates another, and shows that the
  identifier is new. A test shows that a caller cannot give an identifier.
- **D5:** one test for each field kind, on both databases, with negative zero for
  decimal and floating-point numbers. Tests give values of each wrong kind as
  identifiers, state values, field values, and search values. Tests show that an
  incorrect record type is refused. A test reads the actual MariaDB collation.
- **D6:** a test writes the full traceback of each failure and looks for canary
  values, also in errors that the exception refers to. A test interrupts a store
  before and after the database stores it, and during a cancellation.
- **D7:** a test for each environment and URL form, for the backend and Alembic.

## Approval

The frontmatter records the acceptance state. The owner selected D1 to D7 on
2026-12-06. On 2026-12-07, two product reviews returned the package. After the
first (F-1 to F-3), the owner decided the changes to D2, D4, D5, and D6, and the
second read was added to D3. After the second (R-1 and O-1), the owner selected
the random state value in D3 and the rule for negative zero in D5. SPEC-002 did
not change after the second review. Acceptance does not authorize implementation
before the issue-plan approval.

## Related documents

- [PRD-002 Generic asynchronous record operations](../../product/requirements/approved/PRD-002-async-record-operations.md)
- SPEC-002: `docs/specifications/approved/SPEC-002-async-record-operations.md`
- [CHANGE-002 change brief](../../product/changes/CHANGE-002/brief.md)
- [CHANGE-002 threat model](../../product/changes/CHANGE-002/threat-model.md)
- ADR-001: logging architecture

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 12
  input-bytes: 99359
  estimated-input-tokens: 24840
  output-bytes: 24353
  estimated-output-tokens: 6089
  exact-context-used: unavailable
```
