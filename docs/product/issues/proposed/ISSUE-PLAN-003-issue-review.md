# Issue review report: ISSUE-PLAN-003

- **Plan:** `docs/product/issues/approved/ISSUE-PLAN-003-software-factory-v2.md`
- **Reviewer:** `/issue-reviewer`, fresh context, read-only. Recorded by the planning runner as a faithful summary.
- **Verdict:** `pass` (round 2 of 5).

## Round 1: `revise-issue-plan`

| ID | Finding | Resolution |
| --- | --- | --- |
| R1 | ISSUE-302 could not pass OC-1 on the three session workflows before the job split | A known-gap list holds exactly those three entries; ISSUE-304 and ISSUE-305 remove them |
| R2 | The ownership table was not comma-separated exact paths | Rewritten as repository-relative paths; new files carry planned paths |
| R3 | ISSUE-310 and ISSUE-314 shared `flow.py` without an order | ISSUE-314 depends on ISSUE-310 |

## Round 2: `pass`

All three fixes hold. `flow.py` parses 26 dependency rows and 26 ownership rows. There is no cycle and no unordered pair that shares a resource. All 35 criteria of SPEC-003 and OC-1 and OC-2 have one primary leaf.

```elims-follow-up
{"title": "List the workflow-lint test in the ownership of ISSUE-304, ISSUE-305 and ISSUE-312", "type": "maintenance", "components": ["sw-factory"], "finding": "These leaves edit test_workflow_lint.py but do not list it as a resource.", "why_not_blocking": "The dependency order already serializes them.", "suggestion": "Add the path to their resource lists.", "reviewer": "issue-reviewer"}
{"title": "Hold ISSUE-307 until the owner confirms the App or bot identity", "type": "maintenance", "components": ["github-actions"], "finding": "The label-wave workflow labels ISSUE-307 when its dependencies close, before owner step 1 is confirmed.", "why_not_blocking": "The leaf is owner-delivered (owner step 2).", "suggestion": "Add a blocked note until step 1 is confirmed.", "reviewer": "issue-reviewer"}
```
