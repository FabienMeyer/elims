---
description: Run the ELIMS core checks (ruff, mypy, pytest) and report the results
argument-hint: "[quick | python | frontend | docs | all]"
allowed-tools: Bash(uv run ruff:*), Bash(uv run mypy:*), Bash(uv run pytest:*), Bash(uv run mkdocs:*), Bash(npm:*), Bash(npx playwright:*)
---

Run the ELIMS checks for this scope: `$ARGUMENTS` (default: `python`).

- `quick`: ruff check and ruff format check only.
- `python`: the four core checks from `CLAUDE.md`:

  ```text
  uv run ruff check backend packages scripts docs/hooks.py .claude/skills/elims-factory/skills
  uv run ruff format --check backend packages scripts docs/hooks.py .claude/skills/elims-factory/skills
  uv run mypy backend/app packages/elims-cli/src packages/elims-utils/src packages/elims-com/src packages/elims-database/src packages/elims-instruments/src
  uv run pytest --cov --cov-report=term-missing
  ```

- `frontend`: the frontend lint, test, and build commands from
  `docs/operations/command-reference.md`. Run Playwright only if I ask.
- `docs`: the strict MkDocs build from `docs/operations/command-reference.md`.
- `all`: `python`, then `frontend`, then `docs`.

Run each command even if an earlier one fails. Do not change any file.

Report a table with one row per command: command, result (pass or fail),
duration, and the first relevant error. Then list skipped checks and why.
Do not fix anything unless I ask.
