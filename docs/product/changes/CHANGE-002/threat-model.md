# CHANGE-002 threat model

This threat model supports SPEC-002 and ADR-002, generic asynchronous record
operations. The `critical` workflow profile requires it.

- **Date:** 2026-12-06, revised 2026-12-07
- **Owner:** Fabien Meyer
- **State:** proposed. The definition approval and the security review examine
  it.

## Scope

Included: the record operations in `elims-database`, the database configuration
of the backend and Alembic, and the MariaDB port of the development stack.

Excluded: HTTP routes, user identity, authorization rules, and production record
types. This delivery adds none of them.

## Assets

| Asset | Why it is important |
| --- | --- |
| Stored records | Laboratory decisions will depend on correct data. |
| Database password | It gives full access to all records. |
| Field values in failure reports | They can contain laboratory or personal data in later features. |
| Availability of MariaDB | All later features depend on it. |

## Trust boundaries

1. **User input to caller.** Later features will send data from users to the
   record operations. The caller must authorize the user first.
2. **Caller to record operations.** The operations trust that the caller did its
   authorization. They do not trust field names or values.
3. **Record operations to database.** The password crosses this boundary. The
   network path to the external production MariaDB is outside this delivery.
4. **Developer computer to development MariaDB.** The new loopback port crosses
   this boundary.

## Threats

| ID | Threat | Control | Evidence | Remaining risk |
| --- | --- | --- | --- | --- |
| T-01 | Text in a field name or a value changes a database command (injection), or MariaDB converts a value of the wrong kind and selects the wrong record. | Field names must belong to the record type. Values are bound parameters. Strict validation refuses values of the wrong kind (D5). | AC-30, AC-35 | Low |
| T-02 | A failure report shows field values. Driver messages contain them. | Failures contain safe information only and do not refer to the original error (ADR-002 D6). | AC-26 | Low |
| T-03 | An error shows the database URL or password. | The URL stays a secret value. Startup errors name only the setting. | AC-22, AC-23, AC-29 | Low |
| T-04 | A caller overwrites the change of another caller, also with a value from its own transaction that was not stored. | Random state value for each change (D3). | AC-13, AC-14, AC-25, D3 tests | Low |
| T-05 | A caller with old data removes a different record, because an identifier was used again. | Only the database assigns identifiers, and it never uses one again (D4). Removal needs the state value. | AC-15, AC-36, AC-37 | Low |
| T-06 | A user gets a record of another user by guessing its identifier. | None in this delivery. The caller must authorize each request. Production business routes stay closed. | Usage guide, AC-28 | **Medium, for each later feature** |
| T-07 | A user changes a field that the user must not change, because a caller sends all user input to a change. | The identifier and state value cannot be changed. The usage guide tells the caller to select the permitted fields. | AC-08, AC-28 | **Medium, for each later feature** |
| T-08 | A user finds hidden values through repeated searches on a sensitive field. | The caller selects the fields that a user can search. | Usage guide, AC-28 | Low, until a record type has sensitive fields |
| T-09 | Large lists or long transactions make MariaDB slow or not available. | The maximum list is 500 records. A wait that is too long ends as a database failure. | AC-05 | Low. A search on a field without an index can be slow. |
| T-10 | A failure stores half of a transaction. | Transaction block (D2). An interrupted store is complete or has no effect. | AC-11, AC-12, AC-38 | Low |
| T-11 | A person removes records and later denies it. | None. Audit trails are a non-goal of PRD-002. | None | **Medium, for each later feature that permits removal** |
| T-12 | Permanent removal deletes necessary data. | One record for each removal, with its current state value. | AC-09, AC-15 | **Medium.** Recovery needs a database backup. |
| T-13 | Other programs on the developer computer use the development MariaDB with the example password. | The port is on the loopback address only. The production stack publishes no port. Production refuses the example password. | AC-34 | Low. Do not put real laboratory data in a development database. |
| T-14 | Production or development uses SQLite by mistake. | The backend and Alembic refuse to start (D7). | AC-22, AC-23 | Low |
| T-15 | Logs show SQL commands with field values. | The record operations write no logs. SQL output is off by default. ADR-001 keeps the SQLAlchemy logger at `warning`. | Security review | Low |
| T-16 | A rounded value causes an incorrect laboratory decision. | Field types without loss, and an automatic check (D5). | AC-20, AC-21 | Low |
| T-17 | A store is interrupted, and the caller tries again. Records are created twice. | The failure identifies an unknown result (D6). The operations never try a store again. The caller can recognize its own state value, and a second change gives a conflict (D3). The usage guide gives the procedure. | AC-28, AC-38, D3 tests | **Medium, for each later feature** that creates records without a unique field |

## Conditions for later features

T-06, T-07, T-08, T-11, T-12, and T-17 become active when a feature adds a record type.
Before that feature is approved, its own threat model must answer:

1. Who can read, change, and remove each record?
2. Which fields can a user change or search?
3. Is permanent removal permitted? If yes, is an audit trail necessary?
4. Are database backups made, and was a restore tested?
5. How does the feature find out if an interrupted store was completed?

## Result

No threat blocks this delivery, because no feature and no production route uses
the record operations yet. The security review must confirm this result against
the implementation.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 12
  input-bytes: 99359
  estimated-input-tokens: 24840
  output-bytes: 6115
  estimated-output-tokens: 1529
  exact-context-used: unavailable
```
