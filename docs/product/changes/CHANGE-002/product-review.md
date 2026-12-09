# Product review report: PRD-002, SPEC-002, ADR-002

- **Reviewed package:**
  - `docs/product/requirements/approved/PRD-002-async-record-operations.md`
  - `docs/specifications/approved/SPEC-002-async-record-operations.md`
  - `docs/decisions/accepted/ADR-002-async-record-operations.md`
  - `docs/product/changes/CHANGE-002/brief.md` and `threat-model.md`
- **Policy version and profile:** 1.6.0, `critical`
- **Reviewer:** `/product-reviewer`, in a forked fresh context for each round
- **Recorded by:** Claude Code (assistant), on 2026-12-09, from the reviewer's
  results in the session record. The reviewer made no edit and did not approve
  the package.

## Verdict

**`pass`** (round 3, 2026-12-07). No required finding remains.

The owner, Fabien Meyer, gave final approval of the complete package on
2026-12-07, in the `/issue-shaper` command. This report records the review
evidence. It does not record a new approval.

## Review rounds

| Round | Date | Verdict | Required findings | Correction |
| --- | --- | --- | --- | --- |
| 1 | 2026-12-07 | `revise-specification` | F-1 invalid values, F-2 identifiers, F-3 interrupted store | SPEC-002 and ADR-002 revised. The owner approved both again on 2026-12-07. |
| 2 | 2026-12-07 | `revise-architecture` | R-1 state value of a rolled-back change | ADR-002 D3 changed to a random state value. O-1 (negative zero) added to D5. The owner accepted ADR-002 again on 2026-12-07. |
| 3 | 2026-12-07 | `pass` | None | None |

The round 1 and round 2 reports were not kept as files. Their findings and
corrections are recorded in SPEC-002 ("Open questions", "Approval") and ADR-002
("Approval"), and round 3 verified them.

## Round 3 result

### Verification of earlier findings

The reviewer did not have the earlier reports. It verified the corrections
that the artifacts describe.

| Finding | Correction | Result |
| --- | --- | --- |
| F-1, invalid values | Strict validation, AC-35, D5 | Corrected |
| F-2, identifiers | BR-01, BR-02, AC-36, AC-37, D4 | Corrected |
| F-3, interrupted store | Unknown result, AC-38, D2, D6 | Corrected |
| R-1, rolled-back state value | Random state value in D3, tests on both databases, T-04 | Corrected |
| O-1, negative zero | D5 and its tests | Corrected |

Extra lenses: concurrency and retries, persistence and destructive operations,
trust boundaries, public API, and operations. The change factors require them.

Limit: the reviewer did not run MariaDB. Its results rest on the ADR-002
experiment table. The experiment scripts were not kept, and ADR-002 requires
delivery tests that replace them.

### Traceability

| PRD item | Specification coverage | Architecture | Result |
| --- | --- | --- | --- |
| PR-01 Create | BR-01 to BR-03; AC-01, 02, 37 | D1, D4 | Covered |
| PR-02 Read | BR-04; AC-03, 35 | D1, D5 | Covered |
| PR-03 List | BR-05 to BR-08; AC-04 to 06, 30, 35 | D1, D5 | Covered |
| PR-04 Change | BR-09 to BR-11; AC-07, 08, 35, 40 | D3 | Covered |
| PR-05 Remove | BR-12; AC-09, 36 (also AC-15) | D3, D4 | Covered |
| PR-06 Validation | Inputs section; AC-05, 08, 10, 16, 30, 35 | D5 | Covered |
| PR-07 Transaction | Transactions; AC-11, 12, 38, 39 | D2, D6 | Covered |
| PR-08 Conflict | BR-13 to BR-16; AC-13 to 16, 36 | D3 | Covered |
| PR-09 Missing record | Named failures; AC-17 | D6 | Covered |
| PR-10 Constraint violation | Named failures; AC-02, 18 | D6 | Covered |
| PR-11 Same behavior | BR-17 to BR-20; AC-19 to 21, 32 | D3 to D6 | Covered; see N-1 |
| PR-12 MariaDB outside tests | BR-21 to BR-25; AC-22, 23, 31, 33, 34 | D7, routine boundaries | Covered; see N-4 |
| QE-01 Asynchronous | AC-24 | D1 | Covered |
| QE-02 Both databases | AC-19 | CI boundary | Covered |
| QE-03 No lost change | AC-25 | D3 | Covered |
| QE-04 No partial store | AC-11, 38 | D2 | Covered |
| QE-05 Safe reports | AC-26, 29 | D6 | Covered |
| QE-06 Reusable | AC-27 | D1 | Covered |
| QE-07 Usage guide | AC-28 | D1 to D7 | Covered |

### Blocking findings

None.

### Optional findings

All are `low`. None is a deferred-work candidate, because each is inside the
approved scope or is a correction to an artifact.

- **N-1: the rolled-back creation test is ambiguous** (ADR-002 "Verification",
  D3; BR-17). On SQLite 3.49.1, `AUTOINCREMENT` reuses the identifier of a
  rolled-back creation. `[INFERRED]` MariaDB does not. If caller A retries with
  its own identifier, SQLite gives a conflict and MariaDB gives not found. Both
  results protect the data. The test can pass if A targets the record of B.
  ISSUE-PLAN-002 applies this in ISSUE-203 and ISSUE-204.
- **N-2: the PRD body contradicts its approval.** The PRD "Approval" section
  says "Not approved", but the frontmatter records approval by Fabien Meyer on
  2026-12-06. `related_specifications` is empty. The reviewer used the
  frontmatter.
- **N-3: SPEC-002 overstates the check after an unknown result.** It says that
  a read finds out if the transaction was stored. ADR-002 shows that a read of
  an old value is not proof. The usage guide must follow the ADR-002 recovery
  procedure. ISSUE-PLAN-002 applies this in ISSUE-209.
- **N-4: planning note for AC-33.** `.env.example` sets the database host to
  `mariadb`. Compose and a backend on the host both read the root `.env`, but
  that name resolves only inside Compose. The documented host steps need a
  different URL that does not break Compose. ISSUE-PLAN-002 applies this in
  ISSUE-206.
- **N-5: the local checkout was stale** (two commits behind `origin/main`, with
  policy 1.5.0). The owner updated it with `git pull --ff-only` on 2026-12-07.

### Scope and architecture

- **Scope additions:** none unsupported. The list filter, list limit, and
  removal conflict answer PRD open questions. The owner also confirmed the
  loopback port and the fifth named failure.
- **Contradictions:** none material; see N-1 to N-3. There is no conflict with
  ADR-001. SPEC-002 states the overlap with SPEC-001 on startup failures.
- **Uncovered requirements:** none.
- **PRD size gate:** pass. 12 of 12 product requirements, 7 of 8 quality
  expectations, and one primary outcome. No exception is recorded or necessary.
- **Architecture decisions:** none missing. D1 to D7 answer all nine
  architecture questions and compare credible alternatives.
- **`[UNVERIFIED]` production `READ COMMITTED`:** not gate-critical for this
  delivery. It has an owner, a check, a later gate, and a consequence: writes
  fail and store nothing. If it is false and the server cannot change, D3 must
  be reopened before a feature stores production data.

### Workflow profile and evidence contract

- **Profile:** `critical` is recommended and selected. No override exists or is
  necessary.
- **Policy version:** all artifacts say 1.6.0, which matches `origin/main`.
- **Factors:** the six recorded factors match the described effects.
- **Evidence:** no gaps. All 40 acceptance criteria map to evidence. The threat
  model and rollback plan are present.
- **Deterministic checks:** the workflow validator and the policy evaluations
  passed.

### Language

STE-assisted review, not a certification. Terms are consistent, and sentences
are short and mostly atomic. Two minor points:

- AC-09 says that records are equal "in all fields except the identifier".
  Under D3, their state values also differ.
- The residual risk of T-17 is "small" in ADR-002 and "Medium" in the threat
  model.

### Restart or revision target

None. No shaper must reopen a question.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.
