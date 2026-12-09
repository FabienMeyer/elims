---
id: CHANGE-002
title: Generic asynchronous record operations
status: draft
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-06
policy_version: 1.6.0
factors:
  - cross-component
  - deployment
  - destructive-data
  - infrastructure
  - production
  - security
recommended_profile: critical
workflow_profile: critical
profile_override_by: null
profile_override_at: null
profile_override_reason: null
related_prd: docs/product/requirements/approved/PRD-002-async-record-operations.md
---

## Desired outcome

A developer can create, read, list, change, and remove records of any ELIMS
record type through one reusable asynchronous capability. The capability has
the same behavior on MariaDB and SQLite. Production and development use
MariaDB. Tests can use SQLite.

## Affected users and value

- **ELIMS developers (primary):** do not write and test the same record
  operations again for each feature.
- **Reviewers (secondary):** examine one set of rules for errors, validation,
  and transactions.
- **Laboratory personnel (indirect):** get consistent data handling in later
  features.

## Externally observable behavior

- A developer uses the same operations for each record type.
- A caller gets a different named outcome for a missing record, a constraint
  violation, and a concurrent change.
- The caller can make several changes succeed or fail together.
- The backend does not start in development when the configured database is
  not MariaDB.

This change adds no HTTP route and no user-interface behavior.

## Affected components

- `packages/elims-database`: supplies the asynchronous database engine and
  sessions today. It supplies no record operations.
- `backend/`: selects the database from its configuration. In development, it
  uses SQLite when no database is configured.
- Continuous integration: the MariaDB job runs only the backend tests today.

## Reversibility and blast radius

- **Reversibility:** the code change is reversible, because no feature uses it
  at release. A permanent removal of a record is not reversible without a
  database backup.
- **Blast radius:** small at release, because no record type exists. It
  increases with each feature that uses the capability. A defect can then
  affect the data of all these features.

## Data, security, privacy, deployment, infrastructure, and hardware effects

- **Data:** yes. The capability can overwrite and permanently remove records.
  It does not change the schema. Alembic continues to own the schema.
- **Security:** yes. The database configuration contains a password. Error
  reports must not show it. Production business routes stay closed until
  authentication and authorization are configured.
- **Privacy:** none for this change. It adds no record type that stores
  personal data. Reassess for each record type.
- **Production:** yes. The capability will operate on the production MariaDB.
- **Deployment:** yes. A development setup without a MariaDB configuration
  will not start.
- **Infrastructure:** yes. The development stack makes its MariaDB available to
  programs on the same computer, on the loopback address only. The production
  stack does not change.
- **Hardware:** none.

## Assumptions and unknowns

- **Confirmed by the owner on 2026-12-06:** the factors and the `critical`
  profile. The owner added `infrastructure` during specification. The
  assessment under policy 1.6.0 gives the same profile and evidence contract.
- **Confirmed by the owner on 2026-12-06:** no migration and no personal data.
- **Unknown:** none at product level. SPEC-002 records the technical unknowns.

## Workflow assessment

- **Factors:** `cross-component`, `deployment`, `destructive-data`,
  `infrastructure`, `production`, `security`
- **Recommended profile:** `critical`
- **Selected profile:** `critical`
- **Policy version:** 1.6.0
- **Profile reduction:** None.

The `critical` profile also requires a threat model and a rollback plan. The
[threat model](threat-model.md) is in this folder. ADR-002 contains the rollback
plan.

## Minimum evidence contract

| Evidence | Required | Rationale |
| --- | --- | --- |
| Focused tests | Yes | Policy result for the `critical` profile. |
| Regression tests | Yes | Policy result for the `critical` profile. |
| System validation | Yes | Policy result for the `critical` profile. |
| Browser validation | No | The change has no user-interface effect. |
| Security review | Yes | The `security` factor applies. |
| Migration validation | No | The change has no schema effect. |
| Rollback validation | Yes | Policy result for the `critical` profile. |
| Performance validation | No | The `performance` factor does not apply. |
| Operational validation | Yes | The `production`, `deployment`, and `infrastructure` factors apply. |
| Hardware validation | No | The change has no hardware effect. |
| Documentation review | Yes | Policy result for the `critical` profile. |
| Human acceptance | Yes | Policy result for the `critical` profile. |

## Open decisions

| Decision | Owner | State | Resolution |
| --- | --- | --- | --- |
| Scope of the first PRD | Fabien Meyer | Decided | Generic record operations. Asset records and batch import are later PRDs. |
| First consumer | Fabien Meyer | Decided | None. The change supplies the reusable capability and an example record type in tests. |
| Transaction control | Fabien Meyer | Decided | The caller controls the transaction. |
| Removal | Fabien Meyer | Decided | Permanent. |
| Concurrent changes | Fabien Meyer | Decided | The second caller gets an error. |
| Failure outcomes | Fabien Meyer | Decided | A missing record and a constraint violation have different named outcomes. |
| Development database | Fabien Meyer | Decided | MariaDB only. SQLite is permitted only in tests. |
| Find records by field value | Fabien Meyer | Decided | Yes. SPEC-002, BR-07. |
| Limit of a list | Fabien Meyer | Decided | Default 100, maximum 500. SPEC-002, BR-06. |
| Comparison of text values | Fabien Meyer | Decided | Exact. SPEC-002, BR-18. |
| Removal of a record that changed | Fabien Meyer | Decided | Conflict. SPEC-002, BR-15. |
| MariaDB from the host in development | Fabien Meyer | Decided | Available on the loopback address only. SPEC-002, BR-25. |

## Related documents

- [PRD-002 Generic asynchronous record operations](../../requirements/approved/PRD-002-async-record-operations.md)
- [Product vision](../../vision.md)
- [Product and engineering principles](../../principles.md)
- [Package architecture](../../../packages/architecture.md)

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 38
  input-bytes: 68363
  estimated-input-tokens: 17091
  output-bytes: 6635
  estimated-output-tokens: 1659
  exact-context-used: unavailable
```
