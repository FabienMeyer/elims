# ELIMS project instructions

## Repository

ELIMS is a full-stack monorepo. `backend/` contains the FastAPI application
and Alembic migrations. `frontend/` contains the React and TypeScript
application. `packages/` contains independently buildable Python packages.
`docs/` contains aggregate documentation, and `config/` contains deployment
and observability configuration.

Use Python 3.13, uv 0.13.7, and Node.js 24. Run commands from the repository
root unless the command reference says otherwise. Treat
`docs/operations/command-reference.md` and GitHub Actions as the authoritative
sources for commands and required checks.

## Software factory

Use the delivery skills in `.claude/skills/` for product changes. Start a new
or materially changed product behavior with `/idea-shaper`. Follow the skill
handoffs and approval gates in order. Do not bypass human approval, independent
review, issue-label, verification, documentation, or acceptance gates.

The human gates are: PRD approval, definition approval (the specification and
its ADR or no-ADR assessment together), issue-plan approval (it authorizes every
label wave), and human acceptance for leaves above `risk:low`. The standalone
phase commands ask for each approval separately. `/product-workflow-orchestrator`
asks for the PRD (when it is a draft), definition, and issue-plan approvals in
one consolidated decision immediately before publication, together with the
authorization of the previewed GitHub operations. In both paths the human
records approvals with `/approve` and acceptance with `/accept`. For a
consolidated decision, `/approve` a draft PRD first, then the specification,
architecture result, and issue plan in one call. Never run either, or
`flow.py approve --apply` or `flow.py accept --apply`, on your own initiative.
`/next` shows the pending gate or the next command, and `/status` shows the
full report (also kept in the pinned "ELIMS status" issue).

After a leaf receives `rdy-to-implement`, the AFK delivery runner
(`.claude/skills/shared/scripts/afk_delivery.py`, also started by the
`ELIMS delivery` workflow) runs Chapters 5 to 7 in fresh sessions and stops at
human acceptance. A `risk:low` leaf skips Chapter 8 and the merge workflow merges
it after CI. Inside a runner session, the runner owns commits, pushes, pull
requests, and Project status: plan them, but do not apply them.

Do not infer `rdy-to-implement` or `auto-merge`, add them, or begin Chapter 5
implementation without the evidence required by the implementation skill. Do not mutate
GitHub issues, Projects, pull requests, branches, or releases unless the user
explicitly authorizes that mutation. Inspect or dry-run first when a bundled
script supports it.

Follow `docs/contributing/issues-and-branches.md` for issue, label, branch, and
pull-request conventions. Keep product requirements, behavioral
specifications, architecture decisions, implementation, verification,
documentation, and human acceptance as separate evidence.

## Engineering rules

- Preserve unrelated work in a dirty worktree.
- Make the smallest cohesive change that satisfies approved behavior.
- Use TDD when the applicable implementation skill requires it.
- Keep FastAPI routes thin and put use-case behavior in services or domain
  packages. Alembic owns database schema changes.
- Keep credentials, tokens, private request data, and production secrets out of
  source control, logs, tests, and generated evidence.
- Keep production business routes fail-closed until authentication and
  authorization are configured and verified.
- Document behavior, configuration, migration, security, privacy, and
  operational effects when a change introduces them.

## Verification

Run focused checks while developing and proportionate regression checks before
reporting completion. The core Python checks are:

```powershell
uv run ruff check backend packages scripts docs/hooks.py .claude/skills
uv run ruff format --check backend packages scripts docs/hooks.py .claude/skills
uv run mypy backend/app packages/elims-cli/src packages/elims-utils/src packages/elims-com/src packages/elims-database/src packages/elims-instruments/src
uv run pytest --cov --cov-report=term-missing
```

For frontend changes, run the applicable npm lint, test, build, and Playwright
commands from `docs/operations/command-reference.md`. Run strict MkDocs builds
for documentation changes. Use the Docker stack or relevant integration job
when behavior depends on MariaDB, Nginx, Traefik, or another service boundary.

Report exact commands, results, skipped checks, environmental limitations, and
residual risks. Never claim human acceptance, deployment, or merge completion
without explicit evidence.
