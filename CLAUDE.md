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

The factory is the `elims-factory` Claude Code plugin in `.claude/skills/elims-factory/`
(see its `README.md`). It loads after workspace trust; headless runner sessions load it
with `--plugin-dir`. The gate and MCP guard hooks stay in `.claude/settings.json`.

Use the delivery skills in `.claude/skills/elims-factory/skills/` for product changes. Start a new
or materially changed product behavior with `/idea-shaper`. Follow the skill
handoffs and approval gates in order. Do not bypass human approval, independent
review, issue-label, verification, documentation, or acceptance gates.

The human gates are: PRD approval, definition approval (the specification and
its ADR or no-ADR assessment together), and human acceptance of the feature.
The human records approvals with `/approve` and acceptance with `/accept`.
`/product-workflow-orchestrator` asks for the PRD (when it is a draft) and the
definition in one consolidated decision. When only declared limitations stop a
verified leaf in Chapter 6, the human accepts them with `/accept-limitations`.
Never run `/approve`, `/accept`, `/accept-limitations`,
`flow.py approve --apply`, `flow.py approve-plan --apply`,
`flow.py accept --apply`, or `flow.py accept-limitations --apply` on your own initiative. `/next` shows the pending gate
or the next command, and `/status` shows the full report (also kept in the
pinned "ELIMS status" issue).

A `risk:low` or `risk:medium` change needs no human acceptance when its workflow
profile is `trivial` or `standard` and none of its factors keeps the gate
(security, privacy, authorization, migration, production, infrastructure,
destructive data, hardware, deployment, user interface).

Ask the human only for risky decisions; decide the others with the
recommended choice and record them as `[AGENT-DECISION]`
(`.claude/skills/elims-factory/skills/shared/rules/autonomous-decisions.md`). Read and apply
`.claude/learning/lessons.md` before shaping, implementing, or reviewing.
Check library APIs against the installed version (`.venv`, `frontend/node_modules`).
Use MCP servers only as `.claude/skills/elims-factory/skills/shared/rules/mcp-servers.md` allows;
Playwright MCP may only open the local app.

Reviews aim for good enough: only required findings start a correction cycle,
for at most five rounds.
Non-blocking findings go in `elims-follow-up` blocks and become `follow-up`
GitHub issues (`.claude/skills/elims-factory/skills/shared/rules/review-convergence.md`). Inside a
runner session, write only the artifacts of the skill. A test that passes on an
unchanged rerun is flaky (`.claude/skills/elims-factory/skills/shared/rules/flaky-tests.md`), not a
finding.

When an approved definition reaches `main`, the `ELIMS planning` workflow
(`afk_planning.py`) runs product review, issue shaping, and issue review
headless, records the plan's policy approval (its basis is the human
definition approval), publishes the issues, and merges the plan. A question
that the agents may not decide opens an `elims-planning` issue; the owner
answers there. The `ELIMS label waves` workflow then labels one leaf at a time
(`ELIMS_MAX_PARALLEL`) and restarts deliveries that stopped for a transient
reason.

After a leaf receives `rdy-to-implement`, the AFK delivery runner
(`.claude/skills/elims-factory/skills/shared/scripts/afk_delivery.py`, also started by the
`ELIMS delivery` workflow) runs Chapters 5 to 7 in fresh sessions. In feature
mode (the default) the leaf merges into the plan's integration branch after CI,
and when every leaf is merged the `ELIMS feature` workflow prepares one human
acceptance and opens the feature pull request to `main`. In leaf mode each leaf
stops at its own acceptance unless the policy waives it for `risk:low` or
`risk:medium`. Inside a
runner session, the runner owns commits, pushes, pull requests, and Project
status: plan them, but do not apply them.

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
uv run ruff check backend packages scripts docs/hooks.py .claude/skills/elims-factory/skills
uv run ruff format --check backend packages scripts docs/hooks.py .claude/skills/elims-factory/skills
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
