# Issue review report: ISSUE-PLAN-002 (generic asynchronous record operations)

- **Reviewed artifact:** `docs/product/issues/approved/ISSUE-PLAN-002-async-record-operations.md`, after correction round 1
- **Against:** `docs/specifications/approved/SPEC-002-async-record-operations.md` and `docs/decisions/accepted/ADR-002-async-record-operations.md`
- **Review dates:** 2026-12-09 (round 1 and round 2)
- **Reviewer:** `/issue-reviewer`, in a forked fresh context for each round
- **Recorded by:** Claude Code (assistant), as a faithful summary of the reviewer's results. The reviewer made no edit and did not approve the plan.

## Verdict

**`pass`** (round 2). No required finding remains.

## Entry gate

- PRD-002 and SPEC-002 have `status: approved`, and ADR-002 has `status: accepted`.
- The Product Reviewer returned `pass` on 2026-12-07 for this exact package. The evidence is the owner's statement in the `/issue-shaper` command. No separate report file exists.
- The owner gave final approval of the complete package on 2026-12-07.
- The plan has no open planning question.

## Round 1: `revise-issue-plan`

Required findings:

- **R-1 (medium).** ISSUE-207 claimed a check that the host commands still work, and a supporting role for AC-33. No completion criterion or evidence item covered it. SPEC-002 requires that the documented commands work with MariaDB after this delivery.
- **R-2 (medium).** The ADR-002 risk "a migration creates a column without the correct type or collation" had no owner and no leaf.

Issue Shaper corrected both. It also applied follow-ups F-1 (lock wait and deadlock in ISSUE-203) and F-2 (failure contents and no log events in ISSUE-201), and the optional notes O-2, O-3, O-4, and O-7.

Follow-ups from round 1 that the plan did not apply:

```elims-follow-up
{"title": "Compare exclusive resources across published issue plans", "type": "maintenance", "components": ["ci"], "finding": "flow.py eligible_wave compares only leaves of one plan, and not leaves already in delivery. ISSUE-PLAN-001 and ISSUE-PLAN-002 share uv.lock, compose.yml, ci.yml, backend/app/config.py, alembic/env.py, backend/tests and docs/packages/architecture.md.", "why_not_blocking": "The plan documents the overlap; the second pull request must include main and pass checks again.", "suggestion": "Have the label-wave workflow claim resources of open leaves that carry rdy-to-implement in all published plans.", "reviewer": "issue-reviewer"}
{"title": "Align approval-state text in PRD-002 and CHANGE-002", "type": "documentation", "components": ["documentation"], "finding": "The PRD-002 frontmatter is approved, but its 'Approval' section says 'Not approved', and related_specifications is []. CHANGE-002 status is draft. The threat model state is proposed.", "why_not_blocking": "The frontmatter records the approval state, and the owner confirmed the package approval.", "suggestion": "Update the body text and the status fields when the documents merge to main.", "reviewer": "issue-reviewer"}
```

```elims-observation
{"pattern": "supporting-scope-without-completion-criterion", "class": "required", "phase": "issue-review", "components": ["backend"], "lesson": "When a leaf claims a supporting role for an acceptance criterion or has an included-scope check, give it an observable completion criterion and an evidence item."}
{"pattern": "deferred-risk-without-owner", "class": "required", "phase": "issue-review", "components": ["database"], "lesson": "Give every ADR risk deferred to a later delivery a named owner and a leaf that records the check where the later delivery will read it."}
```

## Round 2: `pass`

- R-1 and R-2 are closed. The changed material agrees with SPEC-002, ADR-002, the threat model, and the issue conventions.
- Main issue: `pass`. ISSUE-201 to ISSUE-209: `pass`.
- All 40 acceptance criteria have exactly one primary leaf. All ADR-002 decisions, routine boundaries, and risks have a leaf.
- The dependency graph has no cycle. Safe waves: (1) ISSUE-201, ISSUE-206; (2) ISSUE-208, ISSUE-207; (3) ISSUE-202; (4) ISSUE-203; (5) ISSUE-204; (6) ISSUE-205; (7) ISSUE-209.
- Every leaf has `workflow:critical`, a complete evidence contract, retry budget 3, the `/accept` gate, and the receipt path. `rdy-to-implement` is a planned label of the leaves only.

```elims-follow-up
{"title": "Check for no log events in all five record operations", "type": "security", "components": ["elims-database"], "finding": "The F-2 criterion in ISSUE-201 captures log records only for create and read. ISSUE-202 to ISSUE-205 have no matching criterion for list, change, or remove. Only ISSUE-201 names T-15 in its security review. SPEC-002 'Security and privacy' says 'The record operations must write no log events'.", "why_not_blocking": "No acceptance criterion maps to the rule. Each leaf has a code review and a security review. ADR-001 keeps the SQLAlchemy logger at warning (threat model T-15). The test helper from ISSUE-201 can be reused without a plan change.", "suggestion": "In ISSUE-205, the 'all five operations' proof, add a log-capture assertion for each operation, or add T-15 to the security review of ISSUE-202 to ISSUE-205.", "reviewer": "issue-reviewer"}
```

Optional language notes, not applied: a separate owner column in the ownership table.

## Next gate

Human approval of the plan with `/approve`. This review does not approve the plan and does not publish anything.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.
