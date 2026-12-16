---
id: ISSUE-PLAN-002
title: Generic asynchronous record operations
status: approved
owner: Fabien Meyer
created: 2026-12-07
updated: 2026-12-09
approved_by: Fabien Meyer
approved_at: 2026-12-09
related_prd: PRD-002
related_specifications: [SPEC-002]
related_decisions: [ADR-002]
product_review: pass
issue_review: pass
github_repository: FabienMeyer/elims
github_publication: published
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
planned_labels: [rdy-to-implement]
related_change_brief: docs/product/changes/CHANGE-002/brief.md
policy_version: 1.6.0
workflow_profile: critical
delivery_hold: true
---

## Delivery outcome

Developers create, read, list, change, and remove records of any ELIMS record
type through one asynchronous capability in `elims-database`. It has the same
behavior on MariaDB and SQLite. Development and production use MariaDB only.

The Product Reviewer returned `pass` on 2026-12-07 for PRD-002, SPEC-002, and
ADR-002. The owner gave final approval of the complete package on the same day
and asked the plan to include the optional review notes N-1, N-3, and N-4.

| Note | Subject | Leaf |
| --- | --- | --- |
| N-1 | SQLite can use the identifier of a creation that was rolled back. Tests must not depend on exact numbers. | ISSUE-203, ISSUE-204 |
| N-3 | A read alone does not prove that a transaction was not stored. The guide must use the ADR-002 procedure. | ISSUE-209 |
| N-4 | The host name `mariadb` in `.env.example` works only inside Compose. Host commands need a different URL. | ISSUE-206 |

Identifiers start at ISSUE-201. ISSUE-PLAN-001 uses ISSUE-000 to ISSUE-012, and
the publisher and the traceability files identify an issue by this identifier.

## Main tracking issue

### Title

`[tracking] Generic asynchronous record operations`

### Body

- **Type:** `tracking`
- **Stable identifier:** ISSUE-PLAN-002
- **Outcome:** developers create, read, list, change, and remove records of any ELIMS record type through one asynchronous capability. It has the same behavior on MariaDB and SQLite. Development and production use MariaDB only. This issue contains no implementation work.
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Children:** ISSUE-201 to ISSUE-209.
- **Planned labels:** `type:tracking`, `area:database`, `area:backend`, `area:infrastructure`, `area:ci`, `area:documentation`
- **Owner steps (no agent action):**
  - [ ] Before publication, merge the approved documents of PRD-002 to `main`. The delivery workflow reads them from `main`.
  - [ ] Before ISSUE-208, make sure that `ELIMS_AUTOMATION_TOKEN` has the `workflow` scope, or deliver ISSUE-208 from a local computer. Without the scope, the workflow cannot push the change (`docs/operations/afk-implementation.md`).
  - [ ] Recommended: do not merge a release pull request between ISSUE-201 and ISSUE-209. A version on PyPI cannot be replaced.
- **Closes** when all children close as completed.

## Issue hierarchy

```text
ISSUE-PLAN-002 [tracking] Generic asynchronous record operations
|-- ISSUE-201 [database] Create and read records on MariaDB and SQLite
|-- ISSUE-202 [database] List records and find them by a field value
|-- ISSUE-203 [database] Change records and detect conflicting changes
|-- ISSUE-204 [database] Remove records with protection against wrong removal
|-- ISSUE-205 [database] Guarantee complete transactions and report unknown results
|-- ISSUE-206 [infra] Make the development MariaDB available on the loopback address
|-- ISSUE-207 [backend] Require MariaDB in development and production
|-- ISSUE-208 [ci] Run the elims-database tests on MariaDB
`-- ISSUE-209 [docs] Publish the record operations guide and operator notes
```

The hierarchy has one level. No child tracking issue is necessary.

## Acceptance-criteria traceability

The primary leaf is the leaf that completes the criterion. A supporting leaf
tests or delivers a part of it, for example for one operation.

| Acceptance criterion | Primary leaf issue | Supporting issues | Coverage |
| --- | --- | --- | --- |
| AC-01 | ISSUE-201 | None | Covered |
| AC-02 | ISSUE-201 | None | Covered |
| AC-03 | ISSUE-201 | None | Covered |
| AC-04 | ISSUE-202 | None | Covered |
| AC-05 | ISSUE-202 | None | Covered |
| AC-06 | ISSUE-202 | None | Covered |
| AC-07 | ISSUE-203 | None | Covered |
| AC-08 | ISSUE-203 | None | Covered |
| AC-09 | ISSUE-204 | None | Covered |
| AC-10 | ISSUE-203 | ISSUE-201 | Covered |
| AC-11 | ISSUE-205 | ISSUE-201, ISSUE-203, ISSUE-204 | Covered |
| AC-12 | ISSUE-205 | ISSUE-201 | Covered |
| AC-13 | ISSUE-203 | None | Covered |
| AC-14 | ISSUE-203 | None | Covered |
| AC-15 | ISSUE-204 | None | Covered |
| AC-16 | ISSUE-204 | ISSUE-201, ISSUE-203 | Covered |
| AC-17 | ISSUE-204 | ISSUE-201, ISSUE-203 | Covered |
| AC-18 | ISSUE-204 | ISSUE-201, ISSUE-203 | Covered |
| AC-19 | ISSUE-208 | None | Covered |
| AC-20 | ISSUE-202 | ISSUE-201 | Covered |
| AC-21 | ISSUE-201 | None | Covered |
| AC-22 | ISSUE-207 | None | Covered |
| AC-23 | ISSUE-207 | None | Covered |
| AC-24 | ISSUE-205 | ISSUE-201, ISSUE-202, ISSUE-203, ISSUE-204 | Covered |
| AC-25 | ISSUE-203 | None | Covered |
| AC-26 | ISSUE-205 | ISSUE-201, ISSUE-202, ISSUE-203, ISSUE-204 | Covered |
| AC-27 | ISSUE-201 | None | Covered |
| AC-28 | ISSUE-209 | None | Covered |
| AC-29 | ISSUE-201 | None | Covered |
| AC-30 | ISSUE-204 | ISSUE-201, ISSUE-202, ISSUE-203 | Covered |
| AC-31 | ISSUE-207 | ISSUE-201 | Covered |
| AC-32 | ISSUE-201 | None | Covered |
| AC-33 | ISSUE-206 | ISSUE-207 | Covered |
| AC-34 | ISSUE-206 | None | Covered |
| AC-35 | ISSUE-204 | ISSUE-201, ISSUE-202, ISSUE-203 | Covered |
| AC-36 | ISSUE-204 | None | Covered |
| AC-37 | ISSUE-204 | ISSUE-201 | Covered |
| AC-38 | ISSUE-205 | None | Covered |
| AC-39 | ISSUE-205 | ISSUE-201 | Covered |
| AC-40 | ISSUE-203 | None | Covered |

All 40 criteria have one primary leaf.

## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-201 | None | First leaf. All other record operations use it. |
| ISSUE-202 | ISSUE-201, ISSUE-208 | Extends the operations of the first dependency. The second makes continuous integration test this leaf on MariaDB. |
| ISSUE-203 | ISSUE-202 | Changes the same package. The label-wave script does not compare a new leaf with a leaf in delivery. Thus the dependency is necessary. |
| ISSUE-204 | ISSUE-203 | Uses the conflict protection of its dependency. |
| ISSUE-205 | ISSUE-204 | The proof needs all five operations and all named failures. |
| ISSUE-206 | None | It must come before the refusal of SQLite, so that the documented host commands never stop working. |
| ISSUE-207 | ISSUE-206 | The dependency gives developers a MariaDB on the host before this leaf refuses SQLite in development. |
| ISSUE-208 | ISSUE-201 | The dependency supplies the tests that can run on MariaDB. |
| ISSUE-209 | ISSUE-205, ISSUE-207 | The guide describes the completed operations and the completed database rules. |

The order has two sequences that can run at the same time:

- ISSUE-201, ISSUE-208, ISSUE-202, ISSUE-203, ISSUE-204, ISSUE-205;
- ISSUE-206, ISSUE-207.

ISSUE-209 follows both. There is no cycle.

The human approval of this plan authorizes every label wave. The first wave is
ISSUE-201 and ISSUE-206. In an interactive publication, the publisher adds
`rdy-to-implement` to the first wave. In planning-runner mode, the label-wave
workflow adds it after the published plan reaches `main`. When all dependencies
of a later leaf close as completed, the label-wave workflow adds
`rdy-to-implement` to it without a further approval.

## Parallel ownership

| Issue | Exclusive resources or boundaries | Rationale |
| --- | --- | --- |
| ISSUE-201 | `packages/elims-database`, `uv.lock` | The package and its development dependency. |
| ISSUE-202 | `packages/elims-database` | The same package as ISSUE-201. |
| ISSUE-203 | `packages/elims-database` | The same package as ISSUE-202. |
| ISSUE-204 | `packages/elims-database` | The same package as ISSUE-203. |
| ISSUE-205 | `packages/elims-database` | The same package as ISSUE-204. |
| ISSUE-206 | `compose.yml`, `.env.example`, `docs/operations/command-reference.md`, `docs/operations/development.md` | The development stack and its instructions. |
| ISSUE-207 | `backend/app/config.py`, `backend/app/alembic/env.py`, `backend/tests`, `backend/docs/configuration.md`, `docs/operations/command-reference.md` | The backend settings, their tests, and their instructions. |
| ISSUE-208 | `.github/workflows/ci.yml`, `docs/operations/workflow-reference.md` | The workflow file. |
| ISSUE-209 | `packages/elims-database`, `docs/packages/architecture.md`, `docs/operations/deployment.md` | The package documentation and the operator documentation. |

Leaves of the two sequences share no resource. ISSUE-PLAN-001 (logging) also
changes `uv.lock`, `compose.yml`, `.github/workflows/ci.yml`,
`backend/app/config.py`, `backend/app/alembic/env.py`, `backend/tests`, and
`docs/packages/architecture.md`. The label-wave workflow does not compare two
plans. If both plans are in delivery, the pull request that is second must
include `main` and pass its checks again.

## Issue drafts

### ISSUE-201: [database] Create and read records on MariaDB and SQLite

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer defines a record type, creates a record, and reads it by its identifier. The result is the same on MariaDB and SQLite. A failure shows no stored value.
- **PRD requirements:** PR-01, PR-02, PR-06, PR-07, PR-10, PR-11, QE-05, QE-06
- **Specification acceptance criteria:** AC-01, AC-02, AC-03, AC-21, AC-27, AC-29, AC-32 (primary). Supports: AC-10, AC-11, AC-12, AC-16, AC-17, AC-18, AC-20, AC-24, AC-26, AC-30, AC-31, AC-35, AC-37, AC-39.
- **Included scope:**
  - The base record, with the identifier (D4) and the state value (D3).
  - The field types, strict validation, and the refusal of an incorrect record type when the program loads (D5).
  - The transaction block (D2). It includes the immediate rollback after a constraint violation or a database failure, and records that are not connected to the database.
  - The operations create and read.
  - The named failures not found, validation failure, constraint violation, and database failure (D6).
  - `READ COMMITTED` for MariaDB (D3) and reference checks for SQLite (D5) in `Database`.
  - The example record type, in the tests only. The tests always run on SQLite. They also run on MariaDB when `TEST_DATABASE_URL` is set. `aiomysql` becomes a development dependency of the package.
- **Excluded scope:**
  - List, change, and remove (ISSUE-202 to ISSUE-204).
  - The unknown result of a store (ISSUE-205). Until then, an interrupted store gives a database failure without that type.
  - The MariaDB job in continuous integration (ISSUE-208).
  - The usage guide (ISSUE-209).
- **Dependencies:** None
- **ADR constraints:** ADR-002 D1, D2, D3 (form of the state value, isolation level), D4, D5, D6
- **Completion criteria:**
  - [ ] AC-01, AC-02, AC-03, AC-21, and AC-32 pass on SQLite and MariaDB. AC-27 and AC-29 pass.
  - [ ] One test for each field kind passes on both databases. The tests include negative zero for decimal and floating-point numbers.
  - [ ] A wrong kind of value in an identifier or a field gives a validation failure before it reaches the database.
  - [ ] An incorrect record type is refused when the program loads.
  - [ ] A test ignores a constraint violation, and another test ignores a database failure. In each, a later operation and the end of the block raise the same failure, and nothing is stored.
  - [ ] A failed check rule (MariaDB error 4025) gives a constraint violation on both databases.
  - [ ] A change in memory to a returned record stores nothing.
  - [ ] On MariaDB, tests read the actual collation and the actual isolation level.
  - [ ] The existing public API of `elims-database` does not change.
  - [ ] The tests remove their tables from the MariaDB test database, so that `alembic check` in the backend tests still passes.
  - [ ] Each named failure gives the record type, and the numeric error code of the database when there is one.
  - [ ] A test captures the log records during each operation. The record operations write no log event.
  - [ ] The tests supply a setting that makes a missing MariaDB a test failure, not a skip.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests above, on both databases.
  - Regression tests: the core Python checks of `CLAUDE.md`, the backend tests and the `elims-database` tests on MariaDB (local run, recorded), the `packages` job (Python 3.14 and the lowest declared versions), and the `package-api` check.
  - System validation: from a separate process, use the operations of this leaf on MariaDB 11.8.
  - Security review: threat model T-01, T-02, T-03, T-15, and T-16.
  - Rollback validation: revert the change on a test branch. The root pytest session passes. The previous `main` starts with the same development database, and `/ready` reports success.
  - Operational validation: start the development stack from the candidate. `/ready` reports success on MariaDB.
  - Documentation review: public docstrings, API page, and architecture page of `elims-database`; strict MkDocs builds.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`, `uv.lock`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:database`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** The architecture page and the API page of `elims-database`. They state the new responsibility (D1).
- **Migration and rollout impact:** No migration. The isolation level of `Database` on MariaDB changes. The readiness check is its only current use.
- **Security and privacy impact:** Failures contain no field value and no part of the database URL. Values are bound parameters. No personal data.
- **Assumptions and accepted risks:** `[UNVERIFIED]` The production MariaDB permits `READ COMMITTED` writes. ISSUE-209 documents it. It does not block this leaf.
- **Size-gate result:** `pass`. Seven acceptance criteria and one outcome. The parts cannot deliver value separately: a record cannot be created without a field type, a transaction, and a failure.

### ISSUE-202: [database] List records and find them by a field value

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer lists records in pages and finds records by the value of one field.
- **PRD requirements:** PR-03, PR-06, PR-11
- **Specification acceptance criteria:** AC-04, AC-05, AC-06, AC-20 (primary). Supports: AC-24, AC-26, AC-30, AC-35.
- **Included scope:**
  - The operation list: ascending identifier, limit, and offset (BR-05, BR-06, BR-08).
  - The filter by one field, with a value or with no value (BR-07).
  - Strict validation of the field name, the search value, the limit, and the offset.
- **Excluded scope:**
  - A filter by more than one field, a different order, and a text search. SPEC-002 does not contain them.
  - Change and remove (ISSUE-203, ISSUE-204).
- **Dependencies:** ISSUE-201, ISSUE-208
- **ADR constraints:** ADR-002 D1, D5 (text equality, strict validation), D6
- **Completion criteria:**
  - [ ] AC-04, AC-05, AC-06, and AC-20 pass on SQLite and MariaDB.
  - [ ] An offset after the last record gives an empty list.
  - [ ] A search value of the wrong kind gives a validation failure on both databases. Examples: the text `abc` for a number field, and the number 0 for a text field.
  - [ ] Database command text as a field name gives a validation failure. The same text as a text value is found as text.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests above, on both databases.
  - Regression tests: the core Python checks of `CLAUDE.md`, the MariaDB job, the `packages` job (Python 3.14 and the lowest declared versions), and the `package-api` check.
  - System validation: from a separate process, use the operations of this leaf on MariaDB 11.8.
  - Security review: threat model T-01, T-08, and T-09.
  - Rollback validation: revert the change on a test branch. The root pytest session passes. The previous `main` starts with the same development database, and `/ready` reports success.
  - Operational validation: start the development stack from the candidate. `/ready` reports success on MariaDB.
  - Documentation review: public docstrings and API page of `elims-database`; strict MkDocs builds.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:database`, `risk:medium`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** Public docstrings. They are the source of the API page.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** Field names come from the record type. Values are bound parameters. No personal data.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Four acceptance criteria and one operation.

### ISSUE-203: [database] Change records and detect conflicting changes

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer changes fields of a record. A caller cannot overwrite the change of another caller without knowing it.
- **PRD requirements:** PR-04, PR-06, PR-08, QE-03
- **Specification acceptance criteria:** AC-07, AC-08, AC-10, AC-13, AC-14, AC-25, AC-40 (primary). Supports: AC-11, AC-16, AC-17, AC-18, AC-24, AC-26, AC-30, AC-35.
- **Included scope:**
  - The operation change (BR-09 to BR-11), with its four checks in the order of SPEC-002.
  - The named failure conflict, with the immediate rollback of D2.
  - The locking read, the guarded write, and the second read of D3.
- **Excluded scope:**
  - Remove (ISSUE-204).
  - The unknown result of a store (ISSUE-205).
- **Dependencies:** ISSUE-202
- **ADR constraints:** ADR-002 D2, D3, D5, D6
- **Completion criteria:**
  - [ ] AC-07, AC-08, AC-10, AC-13, AC-14, and AC-40 pass on SQLite and MariaDB. AC-25 passes on MariaDB.
  - [ ] Tests for AC-13 and AC-14 use separate connections. On SQLite they use a database file.
  - [ ] Rollback test for a change, on both databases: A changes a record and rolls back. B changes and stores it. A tries again with its value that was not stored. A gets a conflict, and the change of B stays.
  - [ ] Rollback test for a creation, on both databases: A creates a record and rolls back. B creates and stores a record. A then changes **the record of B** with the state value that A did not store. A gets a conflict. The test does not depend on exact identifier numbers (N-1).
  - [ ] Another caller removes a record during the transaction (the test uses a direct database command). The change gives not found on both databases.
  - [ ] A test ignores a conflict. A later operation and the end of the block raise it, and nothing is stored.
  - [ ] On MariaDB, a lock wait that is too long, or a deadlock, during a change gives a database failure. Nothing from the transaction is stored.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests above, on both databases.
  - Regression tests: the core Python checks of `CLAUDE.md`, the MariaDB job, the `packages` job (Python 3.14 and the lowest declared versions), and the `package-api` check.
  - System validation: from a separate process, use the operations of this leaf on MariaDB 11.8, with 20 concurrent callers (AC-25).
  - Security review: threat model T-01, T-04, and T-07.
  - Rollback validation: revert the change on a test branch. The root pytest session passes. The previous `main` starts with the same development database, and `/ready` reports success.
  - Operational validation: start the development stack from the candidate. `/ready` reports success on MariaDB.
  - Documentation review: public docstrings and API page of `elims-database`; strict MkDocs builds.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:database`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** Public docstrings.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** A defect can lose a stored change of another caller (T-04). No personal data.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Seven acceptance criteria and one operation.

### ISSUE-204: [database] Remove records with protection against wrong removal

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer permanently removes one record. A caller with old data cannot remove a changed record or a different record.
- **PRD requirements:** PR-01, PR-02, PR-03, PR-04, PR-05, PR-06, PR-08, PR-09, PR-10
- **Specification acceptance criteria:** AC-09, AC-15, AC-16, AC-17, AC-18, AC-30, AC-35, AC-36, AC-37 (primary). Supports: AC-11, AC-24, AC-26.
- **Included scope:**
  - The operation remove (BR-12), with its three checks in the order of SPEC-002.
  - The same conflict protection as change (D3).
  - Tests that complete the criteria for all five operations: AC-16, AC-17, AC-18, AC-30, and AC-35.
- **Excluded scope:**
  - Recovery of a removed record, and removal of more than one record. SPEC-002 does not contain them.
  - The unknown result of a store (ISSUE-205).
- **Dependencies:** ISSUE-203
- **ADR constraints:** ADR-002 D2, D3, D4, D6
- **Completion criteria:**
  - [ ] AC-09, AC-15, AC-16, AC-17, AC-18, AC-30, AC-35, AC-36, and AC-37 pass on SQLite and MariaDB.
  - [ ] Tests for AC-15 and AC-36 use separate connections. On SQLite they use a database file.
  - [ ] Tests for AC-36 and AC-37 compare identifiers with the identifiers that the test got. They do not depend on exact numbers (N-1). SQLite can use the identifier of a creation that was rolled back. MariaDB does not.
  - [ ] The two rollback tests of ISSUE-203 also pass with a removal as the second attempt of A.
  - [ ] During the transaction of A, caller B changes or removes the record. A then removes it. A gets a conflict after the change and not found after the removal, on both databases.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests above, on both databases.
  - Regression tests: the core Python checks of `CLAUDE.md`, the MariaDB job, the `packages` job (Python 3.14 and the lowest declared versions), and the `package-api` check.
  - System validation: from a separate process, use the operations of this leaf on MariaDB 11.8.
  - Security review: threat model T-01, T-05, T-11, and T-12.
  - Rollback validation: revert the change on a test branch. The root pytest session passes. The previous `main` starts with the same development database, and `/ready` reports success.
  - Operational validation: start the development stack from the candidate. `/ready` reports success on MariaDB.
  - Documentation review: public docstrings and API page of `elims-database`, with the warning that removal is permanent; strict MkDocs builds.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:database`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** Public docstrings. They state that removal is permanent.
- **Migration and rollout impact:** None. Recovery of removed records is possible only from a database backup.
- **Security and privacy impact:** Permanent loss of data (T-05, T-12). No personal data.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. One operation. Four acceptance criteria are for removal. The other five need only their removal part, because ISSUE-201 to ISSUE-203 test the other operations.

### ISSUE-205: [database] Guarantee complete transactions and report unknown results

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A transaction is stored completely or not at all, also when it is cancelled or its connection ends. The caller can identify an unknown result.
- **PRD requirements:** PR-07, QE-01, QE-04, QE-05
- **Specification acceptance criteria:** AC-11, AC-12, AC-24, AC-26, AC-38, AC-39 (primary). Supports: None.
- **Included scope:**
  - The unknown result as a special type of database failure (D6).
  - The behavior of the block when its store is interrupted or cancelled (D2).
  - The proof of the transaction rules for all five operations and all named failures.
- **Excluded scope:**
  - An automatic second attempt. ADR-002 D2 forbids it.
  - The usage guide (ISSUE-209).
- **Dependencies:** ISSUE-204
- **ADR constraints:** ADR-002 D2, D3 (recovery), D6
- **Completion criteria:**
  - [ ] AC-11, AC-12, AC-24, AC-26, AC-38, and AC-39 pass on SQLite and MariaDB. AC-24 is demonstrated for each of the five operations.
  - [ ] AC-12 uses separate connections. On SQLite it uses a database file.
  - [ ] For each fatal failure, a test ignores it. The end of the block raises it, and nothing is stored.
  - [ ] The full traceback of each named failure, also the unknown result, contains no canary value.
  - [ ] When the database replies to a store with an error, the caller gets the normal named failure, not an unknown result.
  - [ ] On MariaDB, a caller tries again with its earlier state value while the interrupted transaction is still open. The second attempt waits. It gives a conflict if the first was stored, and succeeds if it was not.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `critical`
- **Evidence contract:**
  - Focused tests: the tests above, on both databases.
  - Regression tests: the core Python checks of `CLAUDE.md`, the MariaDB job, the `packages` job (Python 3.14 and the lowest declared versions), and the `package-api` check.
  - System validation: from a separate process, use the operations of this leaf on MariaDB 11.8, and interrupt a store (AC-38).
  - Security review: threat model T-02, T-10, and T-17.
  - Rollback validation: revert the change on a test branch. The root pytest session passes. The previous `main` starts with the same development database, and `/ready` reports success.
  - Operational validation: start the development stack from the candidate. `/ready` reports success on MariaDB.
  - Documentation review: public docstrings and API page of `elims-database`; strict MkDocs builds.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:database`, `risk:critical`, `workflow:critical`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** Public docstrings.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** A defect can store a part of a transaction or show stored values (T-02, T-10). No personal data.
- **Assumptions and accepted risks:** T-17 stays a residual risk for each later feature that creates records without a unique field. ISSUE-209 documents it.
- **Size-gate result:** `pass`. Six acceptance criteria and one outcome: the transaction guarantee.

### ISSUE-206: [infra] Make the development MariaDB available on the loopback address

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer starts the stack, and then runs the backend and Alembic on the host with MariaDB. The documented commands work. Other computers cannot connect to the database.
- **PRD requirements:** PR-12
- **Specification acceptance criteria:** AC-33, AC-34 (primary). Supports: None.
- **Included scope:**
  - The MariaDB port of `compose.yml` on `127.0.0.1` only (BR-25). A setting can select a different host port, as `BACKEND_PORT` does for the backend.
  - The documented host commands for the backend and Alembic. They set an explicit `DATABASE_URL` with `127.0.0.1` in the shell (N-4).
  - A warning: the value in the shell also replaces the value of `.env` for Docker Compose. The documentation shows how to remove it from the shell before a Compose command.
- **Excluded scope:**
  - A change to `compose.production.yml`.
  - A change to the `DATABASE_URL` value of `.env.example`. Its host name `mariadb` is correct inside Compose.
  - The refusal of other databases (ISSUE-207).
- **Dependencies:** None
- **ADR constraints:** ADR-002 routine boundary (loopback port) and D7 (URL form `mysql+aiomysql`)
- **Completion criteria:**
  - [ ] AC-33 and AC-34 pass.
  - [ ] A person follows the documented steps in a new checkout with a `.env` file copied from `.env.example`. Each step succeeds with MariaDB.
  - [ ] After the host commands, the documented steps start the Compose stack again, and `/ready` reports success.
  - [ ] `docker compose -f compose.production.yml config` shows no database port. `compose.production.yml` does not change.
  - [ ] The CI `stack` job passes.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: the rendered Compose configuration shows the port on `127.0.0.1` only.
  - Regression tests: the CI `stack` job and `scripts/smoke.py`.
  - System validation: AC-33 in a new checkout.
  - Security review: threat model T-13; AC-34 from the same computer and from a different network address.
  - Rollback validation: return to the previous `compose.yml` and start the stack again. The data volume stays, and `/ready` reports success.
  - Operational validation: AC-33 and AC-34 on the development stack.
  - Documentation review: command reference and development guide; strict MkDocs build.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `compose.yml`, `.env.example`, `docs/operations/command-reference.md`, `docs/operations/development.md`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:infrastructure`, `area:documentation`, `risk:high`, `workflow:critical`, `impact:operations`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** The command reference and the development guide.
- **Migration and rollout impact:** No migration. Developers start the stack again to get the port.
- **Security and privacy impact:** The development database uses an example password. The loopback address limits access to the same computer (T-13). No personal data.
- **Assumptions and accepted risks:** None.
- **Size-gate result:** `pass`. Two acceptance criteria and one outcome.

### ISSUE-207: [backend] Require MariaDB in development and production

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** The backend and Alembic refuse a database that the environment does not permit, before they use it. The error names `DATABASE_URL` and does not show its value.
- **PRD requirements:** PR-12
- **Specification acceptance criteria:** AC-22, AC-23, AC-31 (primary). Supports: AC-33.
- **Included scope:**
  - The rules BR-21 to BR-24 in the backend settings. Alembic reads the same settings (D7).
  - The configuration guide of the backend.
  - A check that the host commands of ISSUE-206 still work.
- **Excluded scope:**
  - A connection to the server to identify it.
  - The transfer of data from a local SQLite file. SPEC-002 excludes it.
  - Logging of the startup failure. SPEC-001 owns it.
- **Dependencies:** ISSUE-206
- **ADR constraints:** ADR-002 D7
- **Completion criteria:**
  - [ ] AC-22 passes for each environment with a MariaDB, SQLite, other, or missing configuration.
  - [ ] AC-23 passes with Alembic as a separate process.
  - [ ] AC-31 passes on the development stack.
  - [ ] The error names `DATABASE_URL`. A canary password in the URL does not appear in the output.
  - [ ] The existing production checks and the existing backend tests pass.
  - [ ] With this candidate, the documented host steps for the backend and for Alembic succeed with MariaDB (AC-33).
  - [ ] The pull-request title states that MariaDB is required, because Release Please copies it to the changelog. It has no breaking-change marker, because SPEC-002 requires a minor version.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `high`
- **Evidence contract:**
  - Focused tests: backend settings tests; Alembic tests as a separate process.
  - Regression tests: the core Python checks of `CLAUDE.md` and the MariaDB job.
  - System validation: start the backend and Alembic with each configuration. Follow the documented host steps with MariaDB (AC-33).
  - Security review: threat model T-03 and T-14.
  - Rollback validation: AC-31: return to the previous release with the same database.
  - Operational validation: captured startup output for AC-22 and AC-23; `/ready` on the development stack.
  - Documentation review: configuration guide of the backend; strict MkDocs build.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `backend/app/config.py`, `backend/app/alembic/env.py`, `backend/tests`, `backend/docs/configuration.md`, `docs/operations/command-reference.md`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:feature`, `area:backend`, `risk:high`, `workflow:critical`, `impact:operations`, `impact:security`, `rdy-to-implement`
- **Documentation impact:** The configuration guide of the backend. The command reference, if a command changes.
- **Migration and rollout impact:** No migration. A development setup that uses SQLite stops with an error that names the setting.
- **Security and privacy impact:** The error does not show the database URL (T-03). SQLite cannot be used by mistake (T-14). No personal data.
- **Assumptions and accepted risks:** SPEC-001 also changes the startup failure. The delivery that is second must obey both specifications.
- **Size-gate result:** `pass`. Three acceptance criteria and one rule set.

### ISSUE-208: [ci] Run the elims-database tests on MariaDB

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** Continuous integration runs the same record-operation tests on SQLite and MariaDB. A difference between the databases stops a pull request.
- **PRD requirements:** PR-11, QE-02
- **Specification acceptance criteria:** AC-19 (primary). Supports: None.
- **Included scope:**
  - The MariaDB job also runs the `elims-database` tests.
- **Excluded scope:**
  - A new job, and a change to the tests of ISSUE-201.
  - A change to the required checks of the `main` ruleset.
- **Dependencies:** ISSUE-201
- **ADR constraints:** ADR-002 routine boundary (the MariaDB job also runs the `elims-database` tests)
- **Completion criteria:**
  - [ ] AC-19 passes. The pull request links to a workflow run in which the tests pass on both databases.
  - [ ] The MariaDB job uses the setting of ISSUE-201. The job fails if it does not run the MariaDB tests. A skipped test is not a pass.
  - [ ] The backend tests in the same job still pass.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the workflow run of the pull request.
  - Regression tests: all CI jobs of the pull request.
  - System validation: the MariaDB job on a real MariaDB 11.8.
  - Security review: the workflow gets no new permission, secret, or action.
  - Rollback validation: revert the change on a test branch. The previous jobs pass.
  - Operational validation: the job completes in its time limit.
  - Documentation review: comments in the workflow file; workflow reference, if it describes the job.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `.github/workflows/ci.yml`, `docs/operations/workflow-reference.md`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:maintenance`, `area:ci`, `area:database`, `risk:medium`, `workflow:critical`, `rdy-to-implement`
- **Documentation impact:** The workflow reference, if it describes the job.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** No new permission or secret. No personal data.
- **Assumptions and accepted risks:** The delivery workflow can push a change under `.github/workflows/` only if its token has the `workflow` scope. See the owner steps of the main issue.
- **Size-gate result:** `pass`. One acceptance criterion.

### ISSUE-209: [docs] Publish the record operations guide and operator notes

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-002 (main issue)
- **Sources:** PRD-002 (`docs/product/requirements/approved/PRD-002-async-record-operations.md`), SPEC-002 (`docs/specifications/approved/SPEC-002-async-record-operations.md`), ADR-002 (`docs/decisions/accepted/ADR-002-async-record-operations.md`), threat model (`docs/product/changes/CHANGE-002/threat-model.md`)
- **Outcome:** A developer uses the record operations correctly from the published guide. An operator knows what the production MariaDB must permit.
- **PRD requirements:** QE-07
- **Specification acceptance criteria:** AC-28 (primary). Supports: None.
- **Included scope:**
  - The usage guide, with each item of "User-visible behavior and accessibility" in SPEC-002. The examples run as tests.
  - The check after an unknown result. The guide must use the recovery procedure of ADR-002, not the shorter text of SPEC-002 (N-3). Only the state value from the caller's own creation or change proves that the transaction was stored. Any other result is not proof.
  - The limits for later features in the threat model: T-06, T-07, T-08, T-11, T-12, and T-17.
  - In the conditions that a record type must obey: the first delivery that adds a record type must compare the migrated MariaDB columns with the field types, for the column type and the collation. `alembic check` does not prove the collation (ADR-002 risks).
  - The operator note: MariaDB must permit `READ COMMITTED` writes, so `binlog_format` must not be `STATEMENT`.
  - The changelog of `elims-database` and the package overview (`docs/packages/architecture.md`). The changelog states that development needs MariaDB.
- **Excluded scope:**
  - A change to the behavior of the operations.
  - The generated version sections of the root `CHANGELOG.md`. Release Please owns them.
  - The check of the production server. The owner does it before the first feature stores production data.
- **Dependencies:** ISSUE-205, ISSUE-207
- **ADR constraints:** ADR-002 D1 to D7, recovery after an unknown result, and rollback of the package
- **Completion criteria:**
  - [ ] AC-28 passes. A reviewer finds each item of the SPEC-002 list in the guide.
  - [ ] Each example of the guide runs in the tests.
  - [ ] The recovery procedure shows the safe second attempt for a change or a removal, and the unique field that protects a creation.
  - [ ] The guide does not state that a read alone proves that a transaction was not stored.
  - [ ] The guide contains the column check for the first delivery that adds a record type.
  - [ ] The strict MkDocs builds pass.
- **Verification evidence:** the result of each completion criterion for the exact candidate commit, and the evidence contract below.
- **Workflow profile:** `critical`
- **Change factors:** cross-component, deployment, destructive-data, infrastructure, production, security
- **Risk:** `medium`
- **Evidence contract:**
  - Focused tests: the tests that run the examples.
  - Regression tests: the core Python checks of `CLAUDE.md` and the strict MkDocs builds.
  - System validation: a person follows the guide on MariaDB and on SQLite.
  - Security review: the warnings for T-06, T-07, T-08, T-11, T-12, and T-17 are present.
  - Rollback validation: revert the change on a test branch. The documentation builds.
  - Operational validation: an operator can do the `binlog_format` check from the note.
  - Documentation review: independent review of the guide against SPEC-002 and ADR-002.
  - Human acceptance: the owner accepts the exact candidate commit.
  - Not required: browser, migration, performance, and hardware validation.
- **Exclusive resources or boundaries:** `packages/elims-database`, `docs/packages/architecture.md`, `docs/operations/deployment.md`
- **Retry budget:** 3
- **Human gate:** human acceptance of the candidate commit before merge (`/accept`)
- **Evidence receipt:** `artifacts/afk-delivery/<issue>/delivery-receipt.md`
- **Planned labels:** `type:documentation`, `area:documentation`, `area:database`, `risk:medium`, `workflow:critical`, `impact:documentation`, `impact:operations`, `rdy-to-implement`
- **Documentation impact:** This leaf is the documentation.
- **Migration and rollout impact:** None.
- **Security and privacy impact:** The guide tells callers to do authorization and to select the permitted fields. No personal data.
- **Assumptions and accepted risks:** Owns the documentation of the `[UNVERIFIED]` `READ COMMITTED` item, of T-17, and of the risk that a migration creates a column with an incorrect type or collation.
- **Size-gate result:** `pass`. One acceptance criterion.

## Uncovered or duplicate scope

- **Uncovered:** none. Each acceptance criterion and each required evidence type has a leaf.
- **Duplicate:** none. A supporting leaf tests only the part that it delivers.
- **Outside this plan:** HTTP routes, production record types, batch import, audit trails, and authorization (PRD-002).

## Open planning questions

None.

## Assumption and risk ownership

| Item | State | Owning leaf | Verification, mitigation, or reassessment | Required gate |
| --- | --- | --- | --- | --- |
| The external production MariaDB permits `READ COMMITTED` writes. | `[UNVERIFIED]` | ISSUE-209 (documentation) | Fabien Meyer verifies `binlog_format` on the production server. If the claim is false, writes fail and store nothing. | Before the first feature stores production data. It does not block this plan. |
| T-17: a second attempt after an unknown result creates a record twice. | Residual risk in the threat model | ISSUE-205 (failure type), ISSUE-209 (guide) | The recovery procedure of ADR-002, and a unique field. | Each later feature that creates records |
| T-06, T-07, T-08, T-11, T-12: risks of later features. | Residual risk in the threat model | ISSUE-209 (guide) | Warnings in the guide. Production business routes stay closed. | Each later feature that uses the operations |
| A migration creates a column without the correct type or collation. | Risk in ADR-002 | ISSUE-209 (guide). Owner: Fabien Meyer. | No record type exists in this plan. The guide tells the first delivery that adds a record type to compare the migrated MariaDB columns with the field types. | The first delivery that adds a record type |

This plan accepts no new risk.

## Agent decisions

On 2026-12-07, the owner accepted a decomposition into eight leaves. These
decisions change it. None is a risky decision under the autonomous-decision
rule. The owner can overturn each one at the plan approval.

```text
[AGENT-DECISION] D-1: Which local identifiers does this plan use?
- Options: ISSUE-001 to ISSUE-009; ISSUE-201 to ISSUE-209
- Choice: ISSUE-201 to ISSUE-209, and ISSUE-PLAN-002 for the main issue
- Reason: ISSUE-PLAN-001 uses ISSUE-000 to ISSUE-012. The publisher finds issues and the runner names traceability files by these identifiers.
- Reversal: free before publication

[AGENT-DECISION] D-2: Is change and remove one leaf?
- Options: one leaf with 16 criteria; two leaves
- Choice: two leaves, ISSUE-203 (change) and ISSUE-204 (remove)
- Reason: the size gate requires a small set of criteria for one pull request.
- Reversal: free before publication. One more human acceptance.

[AGENT-DECISION] D-3: Which leaf is primary for a criterion that covers several operations?
- Options: the first leaf that touches it; the leaf that completes it
- Choice: the leaf that completes it. Earlier leaves are supporting.
- Reason: a leaf can prove only a criterion that it completes. This also assigns AC-10, which the accepted table did not assign.
- Reversal: free before publication

[AGENT-DECISION] D-4: Does ISSUE-202 wait for the MariaDB job of ISSUE-208?
- Options: depend on ISSUE-201 only; depend on ISSUE-201 and ISSUE-208
- Choice: ISSUE-201 and ISSUE-208
- Reason: then continuous integration tests every later database leaf on MariaDB (PR-11).
- Reversal: free before publication. It delays ISSUE-202 by one leaf.

[AGENT-DECISION] D-5: Which comes first, the loopback port or the refusal of SQLite?
- Options: refusal first (accepted table); port first
- Choice: port first (ISSUE-206), then refusal (ISSUE-207)
- Reason: with the refusal first, the documented host commands stop working until the port exists.
- Reversal: free before publication

[AGENT-DECISION] D-6: How does the changelog state that development needs MariaDB?
- Options: a breaking-change marker; the pull-request title of ISSUE-207 and the package changelog
- Choice: the pull-request title of ISSUE-207 and the package changelog (ISSUE-209)
- Reason: SPEC-002 requires a minor version. A breaking-change marker makes Release Please select a major version.
- Reversal: free before ISSUE-207 merges
```

## Issue review

| Round | Date | Verdict | Required findings | Correction |
| --- | --- | --- | --- | --- |
| 1 | 2026-12-09 | `revise-issue-plan` | R-1 (ISSUE-207: no check of the host steps after the refusal), R-2 (migration-collation risk without owner) | R-1 and R-2 corrected. Follow-ups F-1 and F-2 and notes O-2, O-3, O-4, and O-7 also applied. |
| 2 | 2026-12-09 | `pass` | None | None. One follow-up (FU-1) is recorded in the review report. |

The review report is `docs/product/issues/proposed/ISSUE-PLAN-002-issue-review.md`.

## Approval

The frontmatter records the approval state. The owner approves this plan with
`/approve` after the independent issue review returns `pass`. The approval
authorizes the reviewed plan, its publication, and every label wave.

## GitHub publication

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-PLAN-002 | #87 | <https://github.com/FabienMeyer/elims/issues/87> | None | type:tracking, area:database, area:backend, area:infrastructure, area:ci, area:documentation | Verified 2026-12-09 |
| ISSUE-201 | #88 | <https://github.com/FabienMeyer/elims/issues/88> | ISSUE-PLAN-002 | type:feature, area:database, risk:critical, workflow:critical, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-202 | #89 | <https://github.com/FabienMeyer/elims/issues/89> | ISSUE-PLAN-002 | type:feature, area:database, risk:medium, workflow:critical, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-203 | #90 | <https://github.com/FabienMeyer/elims/issues/90> | ISSUE-PLAN-002 | type:feature, area:database, risk:critical, workflow:critical, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-204 | #91 | <https://github.com/FabienMeyer/elims/issues/91> | ISSUE-PLAN-002 | type:feature, area:database, risk:critical, workflow:critical, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-205 | #92 | <https://github.com/FabienMeyer/elims/issues/92> | ISSUE-PLAN-002 | type:feature, area:database, risk:critical, workflow:critical, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-206 | #93 | <https://github.com/FabienMeyer/elims/issues/93> | ISSUE-PLAN-002 | type:feature, area:infrastructure, area:documentation, risk:high, workflow:critical, impact:operations, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-207 | #94 | <https://github.com/FabienMeyer/elims/issues/94> | ISSUE-PLAN-002 | type:feature, area:backend, risk:high, workflow:critical, impact:operations, impact:security, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-208 | #95 | <https://github.com/FabienMeyer/elims/issues/95> | ISSUE-PLAN-002 | type:maintenance, area:ci, area:database, risk:medium, workflow:critical, rdy-to-implement | Verified 2026-12-09 |
| ISSUE-209 | #96 | <https://github.com/FabienMeyer/elims/issues/96> | ISSUE-PLAN-002 | type:documentation, area:documentation, area:database, risk:medium, workflow:critical, impact:documentation, impact:operations, rdy-to-implement | Verified 2026-12-09 |

Published on 2026-12-09. A read-only check verified each title, stable
marker, label set, open state, and parent relationship. The leaves have no
`rdy-to-implement` yet. The label-wave workflow adds it to ISSUE-201 (#88) and
ISSUE-206 (#93) when it runs after this table reaches `main`.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 24
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 54827
  estimated-output-tokens: 13707
  exact-context-used: unavailable
```
