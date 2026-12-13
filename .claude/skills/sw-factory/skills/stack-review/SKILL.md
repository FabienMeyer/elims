---
name: stack-review
description: Run advisory backend and frontend stack reviews of the current diff in parallel. Use before /code-reviewer or on any branch to catch FastAPI, MariaDB, React, and TypeScript defects early. Never a delivery gate.
argument-hint: "[base ref, optional]"
disable-model-invocation: false
model: sonnet
---

# Stack review

Run the stack reviewers on the current diff and merge their findings. This
review is advisory. It does not replace `/code-reviewer`, does not count as
independent review evidence, and never sets a gate verdict.

1. Use `$ARGUMENTS` as the base ref when given. Otherwise use
   `git merge-base HEAD origin/main`.
2. List the changed files: `git diff --name-only <base>`.
3. Start the reviewers in parallel, each with the base ref:
   - `backend-reviewer` when `backend/`, `packages/`, or an Alembic migration
     changed;
   - `frontend-reviewer` when `frontend/` changed.
   Skip a reviewer whose area did not change.
4. Merge the results. Order findings by severity, remove duplicates, and keep
   each `file:line` citation.

Report the merged findings, the checks that each reviewer ran, what was not
checked, and one `elims-follow-up` block for follow-ups. Remain read-only.
