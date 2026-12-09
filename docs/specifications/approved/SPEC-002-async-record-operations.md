---
id: SPEC-002
title: Generic asynchronous record operations
status: approved
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-07
approved_by: Fabien Meyer
approved_at: 2026-12-07
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_prd: PRD-002
related_decisions: [ADR-002]
related_change_brief: docs/product/changes/CHANGE-002/brief.md
policy_version: 1.6.0
workflow_profile: critical
---

## Summary

This specification defines the observable behavior for PRD-002. It contains:

- five record operations: create, read, list, change, and remove;
- the transaction and conflict behavior of these operations;
- five named failures;
- the database that each environment can use.

The caller is ELIMS code. This delivery adds no HTTP route, CLI command, screen,
or production record type.

## Terms and representations

| Domain term | Meaning | Model, API, or UI representation | Boundary example |
| --- | --- | --- | --- |
| Record | One stored item that has an identifier. | One database row. | An item that a caller prepared but did not create is not a record. |
| Record type | The definition of the fields and rules for a set of records. | One SQLModel table model. | The example record type exists only in tests. |
| Identifier | The value that selects exactly one record of a record type. The capability assigns it. It is a whole number of 1 or more (ADR-002, D4). It is never used for another record of the same record type. | The primary key. | A unique asset tag is not an identifier. The number 0 is not an identifier. |
| State value | A value that identifies the stored state of one record. It is different after each successful change. | A readable value of each record. The architecture result defines its form. | Two records can have the same state value. It has a meaning only for its own record. |
| Caller | The ELIMS code that uses the record operations. | Python code in a service or a package. | A person who uses the frontend is not a caller. |
| Transaction | A group of operations that are all stored or all not stored. | Controlled by the caller. | One operation alone is also in a transaction. |
| Store | To make the operations of a transaction permanent. | A database commit. | An operation that returned a result is not stored until the caller stores its transaction. |
| Unknown result | The state after a failed store, in which the caller cannot know if the database stored the transaction. It occurs when the connection ends, or when the caller is cancelled, after the store request and before the reply. | A database failure that the caller can identify without reading its text. For a cancelled caller: the cancellation. | A failure of a store that the database refused is not an unknown result. The database stored nothing. |
| Named failure | A failure that the caller can identify without reading its text. | See "Failure behavior and edge cases". | An empty list is not a failure. |

## Requirements addressed

| PRD requirement | Specification section | Acceptance criteria |
| --- | --- | --- |
| PR-01 | Business rules: BR-01 to BR-03 | AC-01, AC-02, AC-37 |
| PR-02 | Business rules: BR-04 | AC-03, AC-35 |
| PR-03 | Business rules: BR-05 to BR-08 | AC-04, AC-05, AC-06, AC-30, AC-35 |
| PR-04 | Business rules: BR-09 to BR-11 | AC-07, AC-08, AC-35, AC-40 |
| PR-05 | Business rules: BR-12 | AC-09, AC-36 |
| PR-06 | Inputs, outputs, and validation | AC-05, AC-08, AC-10, AC-16, AC-30, AC-35 |
| PR-07 | Workflows and state transitions: transactions | AC-11, AC-12, AC-38, AC-39 |
| PR-08 | Business rules: BR-13 to BR-16 | AC-13, AC-14, AC-15, AC-16, AC-36 |
| PR-09 | Failure behavior and edge cases | AC-17 |
| PR-10 | Failure behavior and edge cases | AC-02, AC-18 |
| PR-11 | Business rules: BR-17 to BR-20 | AC-19, AC-20, AC-21, AC-32 |
| PR-12 | Business rules: BR-21 to BR-25 | AC-22, AC-23, AC-31, AC-33, AC-34 |
| QE-01 | Compatibility and operational constraints | AC-24 |
| QE-02 | Business rules: BR-17 | AC-19 |
| QE-03 | Business rules: BR-13 to BR-16 | AC-25 |
| QE-04 | Workflows and state transitions: transactions | AC-11, AC-38 |
| QE-05 | Security and privacy | AC-26, AC-29 |
| QE-06 | Summary | AC-27 |
| QE-07 | User-visible behavior and accessibility | AC-28 |

## Workflows and state transitions

### Record states

| Current state | Operation | Next state |
| --- | --- | --- |
| Does not exist | Create | Exists, with an identifier and a state value |
| Exists | Change | Exists, with the same identifier and a different state value |
| Exists | Remove | Does not exist |
| Any | Read or list | No change |

A removed record cannot be recovered through the capability.

### Transactions

1. The caller starts a transaction.
2. The caller does one or more operations. Later operations in the transaction
   can see the results of earlier operations. Other callers cannot.
3. The caller stores the transaction. All its operations become permanent.

If the transaction ends before the store starts, nothing becomes permanent. This
includes a transaction that ends because of an error or a cancellation.

The result of a failed operation for its transaction is:

| Failure | Can the caller continue and store the transaction? |
| --- | --- |
| Not found | Yes. The failed operation has no effect. |
| Validation failure | Yes. The failed operation has no effect. |
| Conflict | No. Nothing from the transaction can be stored. |
| Constraint violation | No. Nothing from the transaction can be stored. |
| Database failure | No. Nothing from the transaction can be stored. A failure of the store itself can be an unknown result. |

### Unknown result of a store

The database stores a transaction completely or not at all. It never stores a
part of it. If the connection ends while the caller stores the transaction, or
if the caller is cancelled at that time, the caller cannot know which of the two
occurred.

1. When the connection ends, the caller gets a database failure that identifies
   an unknown result. When the caller is cancelled, the cancellation continues
   immediately.
2. The capability must not try the store again by itself.
3. Before the caller tries the transaction again, the caller must read the
   records to find out if the database stored it. A second attempt without this
   check can create records twice.

### Change of a record

1. The caller reads a record. The result contains the state value.
2. The caller sends the identifier, that state value, and the fields to change.
3. The capability makes these checks in this order:
   1. The request obeys the input rules. If not: validation failure.
   2. The record exists. If not: not found.
   3. The state value is current. If not: conflict.
   4. The resulting record is valid. If not: validation failure.
4. The capability returns the changed record with its new state value.

A removal makes checks 1, 2, and 3 only.

## Business rules

### Create

| ID | Rule |
| --- | --- |
| BR-01 | The capability must assign the identifier of each new record. A caller must not give an identifier. |
| BR-02 | The identifier of a record must never be used for another record of the same record type, also after the removal of the record. |
| BR-03 | Creation must return the record with its identifier and state value. |

### Read and list

| ID | Rule |
| --- | --- |
| BR-04 | A read must return the record that has the given identifier. |
| BR-05 | A list must be in ascending order of identifier. |
| BR-06 | A list must accept a limit and an offset. The default limit is 100. The maximum limit is 500. The default offset is 0. |
| BR-07 | A caller must be able to list only the records in which one named field is equal to a given value. The limit and the offset then apply to the matching records. |
| BR-08 | A list with no matching record must return an empty list. |

For BR-07, a caller can also find the records in which an optional field has no
value.

### Change and remove

| ID | Rule |
| --- | --- |
| BR-09 | A change must affect only the fields that the caller sends. |
| BR-10 | A change must not change the identifier. |
| BR-11 | A change must return the changed record. |
| BR-12 | A removal must permanently remove only the record that has the given identifier. |

### Conflicts

| ID | Rule |
| --- | --- |
| BR-13 | Each record type must supply a state value. |
| BR-14 | A change and a removal must require the state value that the caller read. |
| BR-15 | When that state value is not current, the operation must fail with a conflict. This also applies when the callers change different fields, or when the caller started its transaction before the other change was stored. |
| BR-16 | A caller must not be able to set the state value. |

### Same behavior on MariaDB and SQLite

| ID | Rule |
| --- | --- |
| BR-17 | Each operation must give the same result or the same named failure on MariaDB and SQLite. |
| BR-18 | Text must be equal only when all its characters are equal. Differences of case, accent, and trailing space make text different. This rule applies to unique values and to BR-07. |
| BR-19 | Both databases must enforce references between records. |
| BR-20 | A value that a caller reads must be equal to the value that was stored. This applies to text, integers, decimal numbers, floating-point numbers, truth values, and UTC date-times with microseconds. |

### Databases by environment

| ID | Rule |
| --- | --- |
| BR-21 | In `development` and `production`, only a MariaDB configuration is permitted. A missing database configuration is not permitted. |
| BR-22 | In `test`, a MariaDB or SQLite configuration is permitted. A missing database configuration selects SQLite, as it does today. |
| BR-23 | A configuration for any other database must be refused in all environments. |
| BR-24 | When the configuration is not permitted, the backend must not start and Alembic must not run. The error must name the setting `DATABASE_URL` and must not show its value. |
| BR-25 | The development stack must make MariaDB available to programs on the same computer, on the loopback address only. The production stack must not change. |

BR-21 to BR-24 examine the configuration. They do not connect to the server to
identify it. The existing production checks continue to apply.

## Inputs, outputs, and validation

| Operation | Required input | Optional input | Output |
| --- | --- | --- | --- |
| Create | Field values | None | The record |
| Read | Identifier | None | The record |
| List | None | Field and value, limit, offset | 0 to 500 records |
| Change | Identifier, state value, one or more fields | None | The changed record |
| Remove | Identifier, state value | None | None |

The capability must give a validation failure for:

- a record that does not obey the rules of its record type, at creation and at
  change. For a change, the complete resulting record is examined;
- text that is longer than the maximum length of its field;
- a field that the record type does not have, in creation, change, or list;
- a change without a state value, or a removal without a state value;
- a change that contains no field, the identifier, or the state value;
- a creation that contains the identifier or the state value;
- an identifier or a state value that is not a valid value of its kind. Examples:
  the number 0 or a negative number as an identifier, and text such as
  `1 OR 1=1` where a number is necessary. The result is a validation failure.
  It is not "not found";
- a value in a creation, a change, or a list filter that is not of the kind of
  its field. The capability must not convert it. Examples: text for a number
  field, a number for a text field, the text `5` for an integer field, and the
  integer `5` for a floating-point field;
- a limit that is less than 1 or more than 500;
- an offset that is less than 0.

## Permissions and access control

The capability has no users, roles, or permissions. Each caller must do its own
authorization before it uses an operation. Production business routes stay
closed until authentication and authorization are configured.

## Failure behavior and edge cases

### Named failures

| Named failure | When it occurs |
| --- | --- |
| Not found | A read, change, or removal selects a record that does not exist. |
| Validation failure | The input is not valid. See "Inputs, outputs, and validation". |
| Conflict | A change or a removal uses a state value that is not current. |
| Constraint violation | The database refuses data because of a rule: a unique value that is in use, or an incorrect reference between records. |
| Database failure | The database does not complete the operation for any other reason, for example an interrupted connection. When the connection ends while the caller stores a transaction, the failure identifies an unknown result. |

A caller must be able to identify each named failure without reading its text.

### Edge cases

| Situation | Result |
| --- | --- |
| Another caller removed the record after this caller read it. | Not found, not a conflict. |
| A caller removes a record that another record refers to. | Constraint violation. Neither record changes. |
| A change sets a field to the value that it already has. | The change succeeds. The state value changes. |
| An offset is after the last record. | An empty list. |
| Another caller adds or removes records between two list requests. | The second page can repeat or skip records. Pages are repeatable only when the records do not change. |
| A caller removes a record, and then creates another record of the same record type. | The new record has a new identifier. A caller that holds the old identifier gets not found. |
| The connection ends while the caller stores a transaction. | A database failure that identifies an unknown result. The database stored all operations or none. |
| The caller is cancelled while it stores a transaction. | The cancellation continues immediately. The database stored all operations or none. |
| An operation gives not found or a validation failure, and the caller then stores the transaction. | The store succeeds. It contains the other operations of the transaction. |
| The table of the record type does not exist. | Database failure. The capability does not create the table. |
| Two transactions wait for each other, or a wait is too long. | Database failure. The caller can try the transaction again. |
| The database finds a problem only when the caller stores the transaction. | The caller gets the applicable named failure at that time. Nothing is stored. |

## Data and migration impact

- This delivery changes no schema and no stored data. It needs no migration.
- The capability must not create, change, or remove tables. Alembic owns the
  schema.
- Data in a local SQLite development database is not moved to MariaDB.

## Security and privacy

- A failure report must contain the name of the failure and the record type. It
  should also name the field or the constraint when the database supplies it.
- A failure report must not contain a field value, a database password, or any
  other part of the database URL. This rule also applies to the original
  database error, if the failure report shows or contains it.
- Field names and values from a caller must not change the meaning of a
  database command.
- The record operations must write no log events. Log events of the host
  process obey SPEC-001.
- The delivery adds no record type that stores personal data.

## User-visible behavior and accessibility

There is no user interface.

The usage guide for developers must contain:

- one example of each operation;
- one example of each named failure and a correct response to it;
- one example of a transaction with several operations;
- one example of the check after an unknown result;
- the conditions that a record type must obey;
- a warning that removal is permanent;
- a warning that the caller must do authorization and must select the fields
  that a user can change.

## Compatibility and operational constraints

- The operations must be asynchronous. While an operation waits for the
  database, other work in the same process must continue.
- The operations are a compatible addition to the public API of
  `elims-database`. The existing public API must not change. The package gets a
  new minor version.
- The changelog must state that development needs MariaDB.
- BR-21 stops some current development setups. The command reference tells
  developers to run the backend and Alembic on the host. Alembic then uses
  SQLite in `development`. The documented commands must work with MariaDB after
  this delivery.
- The MariaDB job in continuous integration must also run the `elims-database`
  tests.
- **Rollback:** the rollback is a return to the previous release. It needs no
  database change, because this delivery changes no schema and no stored data.

## Acceptance criteria

In this table, "the example type" is the example record type in the tests.
Criteria AC-01 to AC-18, AC-20, AC-21, AC-26, AC-30, AC-32, and AC-35 to AC-40 apply to MariaDB
and SQLite.

| ID | PRD requirement | Given | When | Then |
| --- | --- | --- | --- | --- |
| AC-01 | PR-01 | No records of the example type | A caller creates a record and stores the transaction | The result has an identifier and a state value. A read returns the same field values. |
| AC-02 | PR-01, PR-10 | A record exists with the unique value X | A caller creates another record with the value X | The caller gets a constraint violation. The existing record is the same as before. |
| AC-03 | PR-02 | Two records exist | A caller reads one by its identifier | The result is that record. |
| AC-04 | PR-03 | 501 records exist | A caller lists with no limit, with limit 500, and with limit 2 and offset 3 | The results are the first 100 records, the first 500 records, and records 4 and 5, in ascending order of identifier. |
| AC-05 | PR-03, PR-06 | Records exist | A caller lists with limit 0, limit 501, or offset -1 | The caller gets a validation failure. |
| AC-06 | PR-03 | Three records exist. Two have the value X in a field. One has no value in it. | A caller lists by that field with X, with no value, and with an unused value, and lists by an unknown field | The results are the two records, the one record, an empty list, and a validation failure. |
| AC-07 | PR-04 | A record exists | A caller changes one field with the current state value | The result has the new value, the same identifier, and a different state value. The other fields are the same. |
| AC-08 | PR-04, PR-06 | A record exists | A caller sends a change that contains the identifier, the state value as a field, an unknown field, or no field | The caller gets a validation failure. The record is the same as before. |
| AC-09 | PR-05 | Two records exist that have equal values in all fields except the identifier | A caller removes one with its current state value and stores the transaction | A read of that record gives not found. The other record is the same as before. |
| AC-10 | PR-06 | A record exists | A caller creates or changes a record with a value that breaks a rule of the example type, or with text that is too long | The caller gets a validation failure. No record is created or changed. |
| AC-11 | PR-07, QE-04 | A transaction contains one successful operation | The next operation fails with a conflict, a constraint violation, or a database failure, or the transaction is cancelled before the store starts | Nothing from the transaction is stored. An attempt to store it does not succeed. AC-38 covers an interruption during the store. |
| AC-12 | PR-07 | A caller created two records in one transaction and has not stored it. The two callers use separate database connections. | The caller and a second caller read the records, and then the first caller stores the transaction | Before the store, only the first caller can read the records. After the store, both callers can read both records. |
| AC-13 | PR-08 | Callers A and B read the same record | A changes a field and stores it, and then B changes the same field | B gets a conflict. The change from A stays. |
| AC-14 | PR-08 | Callers A and B read the same record, and B started its transaction before A stored a change | A changes one field and stores it, and then B changes a different field | B gets a conflict. The change from A stays. |
| AC-15 | PR-08 | Callers A and B read the same record | A changes it and stores the change, and then B removes it | B gets a conflict. The record still exists with the change from A. |
| AC-16 | PR-06, PR-08 | A record exists | A caller changes or removes it without a state value, or creates a record with an identifier or with a state value | The caller gets a validation failure. No record is created, changed, or removed. |
| AC-17 | PR-09 | No record has a given identifier | A caller reads, changes, or removes that identifier | The caller gets not found, and can tell it from each other named failure without reading its text. |
| AC-18 | PR-10 | Records exist with a unique value and with a reference to another record | A caller uses the unique value again, refers to a record that does not exist, or removes the record that is referred to | The caller gets a constraint violation, and can tell it from each other named failure without reading its text. |
| AC-19 | PR-11, QE-02 | The continuous-integration workflow | It runs for a change to `elims-database` | The same record-operation tests run on SQLite and on MariaDB, and 100% pass on both. |
| AC-20 | PR-11 | A record has the unique text `AB-1` | A caller creates records with `ab-1`, `ÁB-1`, and `AB-1` plus a space, and then lists by `AB-1` | All three creations succeed. The list contains only the first record. |
| AC-21 | PR-11 | The example type has each kind of field in BR-20 | A caller stores a record and reads it in a new transaction | Each value is equal to the stored value. The date-time is in UTC and has its microseconds. |
| AC-22 | PR-12 | Each of `development`, `production`, and `test`, with a MariaDB, SQLite, other, or missing database configuration | The backend starts | It starts only in the combinations that BR-21 to BR-23 permit. Each refusal names `DATABASE_URL` and shows no part of its value. |
| AC-23 | PR-12 | `development` with a SQLite or missing database configuration | Alembic runs | Alembic stops before it changes a database. The error names `DATABASE_URL` and shows no part of its value. |
| AC-24 | QE-01 | An operation waits for the database | Other work runs in the same process | The other work makes progress before the operation completes. This is demonstrated for each of the five operations. |
| AC-25 | QE-03 | One record on MariaDB has a counter of 0 | 20 concurrent callers each add 1, and try again after a conflict or a database failure | The counter is 20. |
| AC-26 | QE-05 | Field values contain a canary text | Each named failure occurs | No failure report contains the canary text, also when the report and its original error are written as a full traceback. |
| AC-27 | QE-06 | The example type | Its source is examined | It contains fields and rules, and 0 operations of its own. |
| AC-28 | QE-07 | The published usage guide | A reviewer compares it with "User-visible behavior and accessibility" | Each item is present, and the examples run. |
| AC-29 | QE-05 | The database URL contains a canary password, and the database is not reachable | A caller does an operation | The caller gets a database failure. Its report contains no part of the database URL. |
| AC-30 | PR-03, PR-06 | Records exist, and a text field holds the value `x'; DROP TABLE y; --` | A caller uses database command text as a field name, as an identifier, as a state value, or as a value for a number field, and also stores and lists by the text value | A field name, an identifier, a state value, or a number value gives a validation failure. The text value is stored and found as text. No other record is read, changed, or removed, and no table is changed. |
| AC-31 | PR-12 | This release runs on the development stack | The operator returns to the previous release with the same database | The backend starts, and `/ready` reports success. |
| AC-32 | PR-11 | A database without the table of the example type | A caller does an operation | The caller gets a database failure. The database still has no such table. |
| AC-33 | PR-12 | A new checkout on a developer computer | The developer follows the documented steps to start the stack, to start the backend on the host, and to run Alembic on the host | Each step succeeds with MariaDB. |
| AC-34 | PR-12 | The development stack runs | A program connects to the MariaDB port from the same computer, and from a different network address | The first connection succeeds. The second is refused. The configuration of the production stack publishes no database port. |
| AC-35 | PR-02, PR-03, PR-04, PR-06 | Records exist | A caller reads, changes, or removes with the identifier 0, a negative number, or the text `1 OR 1=1`; lists by a number field with the text `abc`; lists by a text field with the number 0; or sets an integer field to the text `5`, or a floating-point field to the integer `5` | Each request gives a validation failure. No record is returned, changed, or removed, and the results are the same on both databases. |
| AC-36 | PR-05, PR-08 | Caller A read record 7. Caller B removed record 7 and created a new record. | A removes record 7 with the state value that A read | A gets not found. The new record is the same as before. |
| AC-37 | PR-01 | Three records exist | A caller removes the newest record, creates a record, and then creates a record with a given identifier | The new record has an identifier that is different from all earlier identifiers, also on SQLite. The creation with a given identifier gives a validation failure. |
| AC-38 | PR-07, QE-04 | A transaction contains two operations | In three runs, a test ends the connection after the database stored the transaction, ends the connection before the store request reaches the database, or cancels the caller during the store | In the first two runs, the caller gets a database failure that identifies an unknown result, and can tell it from each other failure without reading its text. In the third run, the caller is cancelled. In each run, a read in a new transaction finds both operations or none, never one. The capability does not repeat the store, and no connection stays in use. |
| AC-39 | PR-07 | A transaction contains a successful creation | The next operation gives not found, or a validation failure, and the caller stores the transaction | The store succeeds. The record from the creation exists. The failed operation had no effect. |
| AC-40 | PR-04 | A record exists | A caller changes a field to the value that it already has | The change succeeds. The state value is different. |

## Verification plan

### Minimum evidence contract

| Evidence | Required | Specification rationale | Acceptance criteria |
| --- | --- | --- | --- |
| Focused tests | yes | Each operation and each failure has a test. | AC-01 to AC-27, AC-29, AC-30, AC-32, AC-35 to AC-40 |
| Regression tests | yes | The existing engine, session, and backend behavior must not change, except for BR-21 to BR-24. | AC-19, AC-22 |
| System validation | yes | The operations and the development stack must work with a real MariaDB. | AC-12 to AC-15, AC-25, AC-33, AC-36, AC-38 |
| Browser validation | no | There is no user interface. | None |
| Security review | yes | Failure reports, database commands, and the database configuration. | AC-22, AC-23, AC-26, AC-29, AC-30, AC-34, AC-35 |
| Migration validation | no | There is no schema change. | None |
| Rollback validation | yes | The `critical` profile requires it. | AC-31 |
| Performance validation | no | There is no performance threshold. QE-01 is a functional test. | None |
| Operational validation | yes | The database rules change how the backend and Alembic start. The development stack makes a database port available. | AC-22, AC-23, AC-31, AC-33, AC-34 |
| Hardware validation | no | There is no hardware effect. | None |
| Documentation review | yes | The usage guide, command reference, configuration guide, and changelog change. | AC-28, AC-33 |
| Human acceptance | yes | The `critical` profile requires it. | AC-28, AC-33 |

The contract is the minimum computed from the linked change brief. The
specification may strengthen it. A reduction requires a revised change brief
and its recorded human profile exception; specification text alone cannot
weaken the contract.

### Acceptance-to-evidence mapping

| Acceptance criterion | Evidence types | Environment or boundary | Required artifact |
| --- | --- | --- | --- |
| AC-01 to AC-11, AC-16 to AC-18 | Focused tests | Package tests on SQLite and MariaDB | Test results from both databases |
| AC-12 to AC-15, AC-36 | Focused tests, system validation | Two transactions on separate connections: a database file on SQLite, and MariaDB. A shared in-memory SQLite database does not qualify. | Test results from both databases |
| AC-19 | Focused tests, regression tests | Continuous-integration workflow | Workflow run with both jobs |
| AC-20, AC-21 | Focused tests | Package tests on SQLite and MariaDB | Test results from both databases |
| AC-22 | Focused tests, regression tests, security review, operational validation | Backend test suite; backend process | Test results; captured startup output |
| AC-23 | Focused tests, security review, operational validation | Alembic run as a subprocess | Test results; captured output |
| AC-24 | Focused tests | One process with an operation that is made to wait | Test results |
| AC-25 | Focused tests, system validation | Concurrent callers on MariaDB | Test results |
| AC-26, AC-30, AC-35 | Focused tests, security review | Package tests on SQLite and MariaDB | Test results; review record |
| AC-37, AC-39, AC-40 | Focused tests | Package tests on SQLite and MariaDB | Test results from both databases |
| AC-38 | Focused tests, system validation | An interruption that the test causes at the driver boundary, on SQLite and on MariaDB | Test results from both databases |
| AC-27 | Focused tests | Example record type in the tests | Code review record |
| AC-28 | Documentation review, human acceptance | Published usage guide | Review record; result of the examples |
| AC-29 | Focused tests, security review | A database address that is not reachable | Test results; review record |
| AC-31 | Rollback validation, operational validation | Development stack with MariaDB | Record of the steps and the `/ready` results |
| AC-32 | Focused tests | Empty SQLite and MariaDB databases | Test results from both databases |
| AC-33 | System validation, operational validation, documentation review, human acceptance | New checkout and the development stack | Record of the steps and their results |
| AC-34 | Security review, operational validation | Development stack and production stack configuration | Record of the connection results and the stack configurations |

## Architecture questions

ADR-002 answers these questions. It also refers to the threat model that the
`critical` profile requires: `docs/product/changes/CHANGE-002/threat-model.md`.

1. What form does the state value have, and how does each record type supply it
   (BR-13 to BR-16)?
2. How does the capability assign identifiers (BR-01)?
3. How do MariaDB and SQLite compare text in the same way, and who makes sure
   that each record type and migration obeys this (BR-18)?
4. How do both databases keep the values in BR-20 equal? The default column
   types of the two databases can differ in precision.
5. How does a test database enforce references on SQLite (BR-19)?
6. How does the caller control the transaction together with the existing
   request sessions of the backend?
7. How are database errors changed into named failures without their values?
   The messages of database drivers can contain field values.
8. Which configurations identify MariaDB (BR-21 to BR-23)? SQLAlchemy has more
   than one URL form for it.
9. Which component owns each part? `elims-database` states today that it owns
   only the engine and session lifecycle.

## Dependencies

- MariaDB 11.8 in the development stack and in continuous integration.
- **SPEC-001:** in `production`, a startup failure must name the invalid setting
  in its failure event. The delivery that is second must obey both
  specifications. Neither delivery must wait for the other.

- **Later PRD for batch import of records:** it cannot give identifiers (BR-01).
  It must define how it finds the records that it replaces, for example by a
  unique value. The owner decides this when that PRD is shaped.

## Assumption lifecycle

| State | Claim | Owner | Verification or mitigation | Resolution gate or reassessment | Consequence if false |
| --- | --- | --- | --- | --- | --- |
| Verified | MariaDB 11.8 and SQLite can both obey BR-18 and BR-20 without a change to the approved behavior. | Fabien Meyer | Experiment on both databases on 2026-12-06. ADR-002 records the results. | Definition approval | BR-18 or BR-20 must change, or PR-11 returns to the owner. |
| Verified | No record type exists, so no stored data is affected. | Fabien Meyer | Examination of `backend/app/api` and the migrations on 2026-12-06. | Definition approval | The delivery needs a migration and a data-loss analysis. |

## Open questions

None. On 2026-12-06, Fabien Meyer confirmed these items:

1. **PRD-002 open questions.** BR-07, BR-06, BR-18, and BR-15 answer questions
   1 to 4, in that order.
2. **MariaDB from the host.** The development stack makes MariaDB available on
   the loopback address only (BR-25). CHANGE-002 has the added factor
   `infrastructure`.
3. **Failed operations in a transaction.** After a conflict, constraint
   violation, or database failure, nothing from the transaction can be stored.
   The exception is an interrupted store (item 11). After not found or a
   validation failure, the caller can continue.
4. **Database failure.** This fifth named failure covers all other database
   problems.
5. **Limit above 500.** It is refused. It is not reduced to 500.
6. **Text.** Accents and trailing spaces also make text different (BR-18).
7. **Stored values.** They are read back without loss, decimal numbers included
   (BR-20).
8. **Record that another caller removed.** The result is not found, not a
   conflict.

On 2026-12-07, Fabien Meyer accepted these answers to the required findings of
the product review:

<!-- markdownlint-disable MD029 -- the numbers continue the list above; "item 11" refers to them -->

9. **Invalid values (F-1).** An identifier, a state value, or a value of the
   wrong kind gives a validation failure. The capability does not convert
   values. The number 0 is not an identifier. It is not "not found".
10. **Identifiers (F-2).** Only the capability assigns identifiers. A caller
    cannot give one. An identifier is never used again. This replaces the
    constraint violation for a used identifier. The later PRD for batch import
    must decide how it finds the records that it replaces.
11. **Interrupted store (F-3).** The database stores a transaction completely or
    not at all. After a connection ends during a store, the result is unknown.
    The caller gets a failure that says so, and checks before it tries again.
    The same rule applies to a caller that is cancelled during a store. Found
    during architecture shaping.

<!-- markdownlint-enable MD029 -->

This revision also answers the optional findings O-1, O-3, O-4, and O-5. The
definition approval confirms these changes: AC-39 and AC-40, the removed edge
case, and separate connections for the tests.

## Approval

The frontmatter records the approval state. Fabien Meyer approved an earlier
version on 2026-12-06. The product review then returned it for revision. The
owner approves this specification together with ADR-002. Approval does not
authorize implementation before the issue-plan approval.

## Implementation evidence

None.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 23
  input-bytes: 108543
  estimated-input-tokens: 27136
  output-bytes: 36137
  estimated-output-tokens: 9035
  exact-context-used: unavailable
```
