---
id: PRD-002
title: Generic asynchronous record operations
status: approved
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-06
approved_by: Fabien Meyer
approved_at: 2026-12-06
frozen: false
frozen_by: null
frozen_at: null
freeze_reason: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_specifications: []
related_prds: []
related_change_brief: docs/product/changes/CHANGE-002/brief.md
policy_version: 1.6.0
workflow_profile: critical
---

## Executive summary

ELIMS has no shared way to store and change records. This PRD defines one
reusable asynchronous capability to create, read, list, change, and remove
records of any record type. The capability has the same behavior on MariaDB,
for production and development, and on SQLite, for tests.

No feature uses the capability at release. Asset records and batch import are
later PRDs that depend on it.

## Problem statement

ELIMS can connect to a database, but it has no record operations. Each new
feature must write its own. Features can then handle errors, validation,
transactions, and concurrent changes in different ways. These differences can
cause lost or incorrect laboratory data.

Development can also use SQLite without a warning. A defect that occurs only on
MariaDB can then stay hidden until a later stage.

## Background and evidence

- `packages/elims-database` supplies an asynchronous engine and sessions for
  SQLModel. It supplies no record operations.
- The backend has no record type at this time. Migration `0002_drop_items`
  removed the example record type.
- `backend/app/config.py` uses SQLite when `DATABASE_URL` is not set. Only the
  production environment rejects SQLite.
- The backend tests use SQLite by default. A continuous-integration job also
  runs them on MariaDB. That job does not run the package tests.
- The owner supplied a synchronous proof of concept. It contains generic
  operations, asset operations with unique tags, and batch import.

## Users and stakeholders

| User or stakeholder | Need or interest | Impact |
| --- | --- | --- |
| ELIMS developer | Use the same record operations for each feature. | High |
| Reviewer | Verify one set of data rules with automated evidence. | Medium |
| Administrator | Operate only MariaDB outside tests. | Medium |
| Laboratory personnel | Have data that is not lost or silently overwritten. | Medium, after a feature uses the capability |

## Goals

- A developer uses one capability for the records of each feature.
- A caller does not lose data because of a concurrent change or a partial
  failure.
- A caller knows why an operation failed.
- A test result on SQLite predicts the behavior on MariaDB.

## Non-goals

- A new record type, HTTP route, CLI command, or screen.
- A change to the database schema.
- An audit trail, a history of changes, or the recovery of removed records.
- Authentication and authorization.
- Support for a database other than MariaDB and SQLite.

## User journeys and use cases

1. **Add a feature.** A developer defines a record type. The developer uses the
   capability to create, read, list, change, and remove its records. The
   developer writes no operations for that record type.
2. **Change several records together.** A caller changes two records as one
   transaction. The second change fails. Neither change is stored.
3. **Prevent a lost change.** Callers A and B read the same record. Caller A
   stores a change. Caller B then tries to store a change. Caller B gets a
   conflict, and the change from caller A stays.
4. **Handle a failure.** A caller creates a record with a value that must be
   unique but is already in use. The caller gets a constraint violation. For a
   record that does not exist, the caller gets a different outcome.
5. **Start development.** A developer starts the backend in development
   without a MariaDB configuration. The backend does not start.

## Terms and domain language

| Preferred term | Definition | Synonyms or deprecated terms | Scope and source |
| --- | --- | --- | --- |
| Record | One stored item that has an identifier. | Row, entry | PRD-002 |
| Record type | The definition of the fields and rules for a set of records. | Model, table | PRD-002 |
| Identifier | The value that selects exactly one record of a record type. | ID, primary key | PRD-002 |
| Caller | The ELIMS code that uses the record operations. | Client, consumer | PRD-002 |
| Transaction | A group of operations that are all stored or all not stored. | Unit of work | PRD-002 |
| Conflict | The outcome when a caller tries to change a record that changed after the caller read it. | Stale write, lost update | PRD-002 |
| Constraint violation | The outcome when the database refuses data because of a rule, for example a unique value. | Integrity error | PRD-002 |

Scenario tests for the terms:

- **Transaction, normal:** a caller creates two records in one transaction. Both
  are stored.
- **Transaction, failure:** the second creation fails. Neither record is stored.
- **Conflict, normal:** two callers change the same field of one record. The
  second caller gets a conflict.
- **Conflict, boundary:** two callers change different fields of one record.
  The second caller gets a conflict, because the record changed. See the
  assumptions.
- **Constraint violation, normal:** a caller uses a unique value again. The
  outcome is a constraint violation.
- **Constraint violation, boundary:** a caller supplies text for a number
  field. Validation refuses the data before it is stored. This is not a
  constraint violation.

## Product requirements

| ID | Requirement | Priority | Rationale |
| --- | --- | --- | --- |
| PR-01 | A caller must be able to create a record of any record type. | Must | Each feature must store data. |
| PR-02 | A caller must be able to read one record by its identifier. | Must | Each feature must get a specific record. |
| PR-03 | A caller must be able to list the records of a record type. | Must | Features must show or process sets of records. |
| PR-04 | A caller must be able to change one record, selected by its identifier. | Must | The identifier prevents a change to the wrong record. |
| PR-05 | A caller must be able to permanently remove one record, selected by its identifier. | Must | Owner decision: removal is permanent. |
| PR-06 | The capability must refuse data that does not obey the rules of its record type, at creation and at change. | Must | Invalid data must not enter the database. |
| PR-07 | A caller must be able to group several operations in one transaction that the caller controls. | Must | Related changes must succeed or fail together. |
| PR-08 | When a record changed after the caller read it, a change by that caller must fail with a conflict. | Must | Owner decision: a caller must not silently overwrite another change. |
| PR-09 | A read, change, or removal of a record that does not exist must give a named outcome that differs from all other failures. | Must | The caller must be able to respond to a missing record. |
| PR-10 | A constraint violation must give a named outcome that differs from all other failures. | Must | The caller must be able to respond to refused data. |
| PR-11 | Each operation must have the same observable behavior on MariaDB and SQLite. | Must | Tests on SQLite must predict production behavior. |
| PR-12 | Outside the test environment, the backend must not start unless the configured database is MariaDB. | Must | Owner decision: production and development use MariaDB. |

Priority values are `Must`, `Should`, `Could`, or `Won't` for this release.

## Quality expectations

| ID | Expectation | Measure or threshold |
| --- | --- | --- |
| QE-01 | Operations are asynchronous. | While an operation waits for the database, other work in the same process continues. A test demonstrates this for each operation. |
| QE-02 | Behavior is the same on both databases. | One set of behavior tests passes 100% on SQLite and on MariaDB in continuous integration. |
| QE-03 | Concurrent changes lose no data. | 0 lost changes in the concurrency tests on MariaDB. |
| QE-04 | A failed transaction stores nothing. | 0 partial changes in the failure tests on both databases. |
| QE-05 | Failure reports are safe. | 0 failure reports show a database password or a stored field value. |
| QE-06 | The capability is reusable. | The example record type in the tests needs 0 operations of its own. |
| QE-07 | A developer can learn the capability. | One usage guide has an example of each operation and each named failure. |

## Scope

### Included

- Operations to create, read, list, change, and remove records of any type.
- Validation, transactions, conflicts, and named failures.
- The same behavior on MariaDB and SQLite.
- The rule that only tests can use SQLite.
- An example record type, in tests only.
- A usage guide for developers.

### Excluded

- Asset records with unique tags: later PRD.
- Batch import of records by identifier: later PRD.
- Record types for production use.
- HTTP routes, CLI commands, and screens.
- Schema changes.
- Audit trails and the recovery of removed records.

## Size assessment

- **Primary outcome:** a developer uses one dependable capability for the
  records of any feature.
- **Independently valuable:** yes. Each later feature that stores records can
  use it, also if the sibling outcomes are never delivered.
- **Product requirements:** 12 (maximum 12 without an approved exception)
- **Quality expectations:** 7 (maximum 8 without an approved exception)
- **Sibling outcomes excluded or deferred:** asset records with unique tags;
  batch import of records by identifier.
- **Dependencies on sibling PRDs:** none. The sibling PRDs depend on this PRD.
- **Size result:** pass
- **Approved exception:** None.

## Assumptions

- A change to any field of a record causes a conflict for a caller that read
  the record before that change. The owner has not stated this explicitly.
- Each record has one identifier, and the identifier does not change.
- The test environment can use SQLite or MariaDB.

## Constraints

- The capability must be asynchronous and use SQLModel. This is an owner
  decision.
- The existing `DATABASE_URL` setting continues to select the database.
- Alembic owns all schema changes. The capability must not create or change
  tables.
- Production business routes stay closed until authentication and
  authorization are configured.
- Log events must obey the logging rules in PRD-001.

## Dependencies

- A MariaDB service is necessary for development and continuous integration.
  The Docker stack and the continuous-integration workflow already contain one.
- No dependency on a sibling PRD.

## Risks and mitigations

| Risk | Likelihood | Impact | Product response or decision needed |
| --- | --- | --- | --- |
| A permanent removal deletes data that the laboratory needs. | Medium | High | Removal selects one record by identifier (PR-05). Each later feature decides if it permits removal. |
| MariaDB and SQLite compare text differently, so a test passes but production fails. | High | High | PR-11 and QE-02. Open question 3. |
| Conflict detection puts a condition on each record type. | High | Medium | The specification defines the condition before the first feature uses the capability. |
| Development setups stop because they use SQLite. | Medium | Low | PR-12 is intentional. Documentation tells developers how to configure MariaDB. |
| Without a real consumer, the capability does not match later needs. | Medium | Medium | The example record type tests each requirement. The asset PRD is the first check. |

## Success measures

| Measure | Current baseline | Target | Evaluation method |
| --- | --- | --- | --- |
| Record operations available to all features | 0 | 5: create, read, list, change, remove | System validation |
| Behavior tests that run on both databases | 0 | 100% of record-operation tests | Continuous-integration history |
| Environments that accept SQLite | Development and test | Test only | Operational validation |
| Later features that write their own basic operations | Not applicable | 0 | Code review of later features |

## Rollout and adoption considerations

- The release has no effect on stored data, because no feature uses the
  capability.
- Developers who use SQLite in development must configure MariaDB before they
  upgrade.
- Data in a local SQLite database is not moved to MariaDB.

## Open questions

Question 3 must have an answer before specification approval. The other
questions can also be answered during specification.

1. **Find by field value.** Must a caller be able to list only the records
   that have a given field value? The proof of concept can find one record
   this way. Recommendation: yes, as part of PR-03.
2. **Limit of a list.** Must a list have a maximum number of records, so that a
   large set does not overload the backend? Recommendation: yes.
3. **Comparison of text.** Are `AB-1` and `ab-1` the same value? By default,
   MariaDB treats them as the same and SQLite does not. Recommendation: treat
   them as different.
4. **Removal after a change.** If a record changed after the caller read it,
   must a removal also fail with a conflict? Recommendation: yes.

## Product decisions

| Date | Decision | Decision maker | Rationale |
| --- | --- | --- | --- |
| 2026-12-06 | This PRD covers generic record operations. Asset records and batch import are later PRDs. | Fabien Meyer | Each outcome has independent value and needs different decisions. |
| 2026-12-06 | Supply only the reusable capability, with an example record type in tests. | Fabien Meyer | No production record type exists. |
| 2026-12-06 | The caller controls the transaction. | Fabien Meyer | Several changes must succeed or fail together. |
| 2026-12-06 | Removal is permanent. | Fabien Meyer | There is no confirmed need to keep the history of removed records. |
| 2026-12-06 | A concurrent change gives the second caller an error. | Fabien Meyer | A caller must not silently overwrite another change. |
| 2026-12-06 | A missing record and a constraint violation have different named outcomes. | Fabien Meyer | The caller must know why an operation failed. |
| 2026-12-06 | Production and development use MariaDB. Only tests can use SQLite. | Fabien Meyer | Development must match production. |
| 2026-12-06 | The capability is asynchronous and uses SQLModel. | Fabien Meyer | Stated in the original request. |

## Approval

Not approved. This PRD waits for human PRD approval by the owner. Approval of
this PRD does not authorize implementation.

## Related documents

- [CHANGE-002 change brief](../../changes/CHANGE-002/brief.md)
- [Product vision](../../vision.md)
- [Product and engineering principles](../../principles.md)
- [Package architecture](../../../packages/architecture.md)

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 38
  input-bytes: 68363
  estimated-input-tokens: 17091
  output-bytes: 14941
  estimated-output-tokens: 3736
  exact-context-used: unavailable
```
