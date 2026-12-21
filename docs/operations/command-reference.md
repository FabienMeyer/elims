# Command reference

Run commands from the repository root unless a section says otherwise. The GitHub Actions workflows remain authoritative for required verification.

## Prerequisites

- Python 3.13 or newer
- uv 0.13.7 (the version used in CI)
- Node.js 24 and npm
- Docker with Docker Compose
- Git and GitHub CLI for repository workflows

Install Claude Code to run the repository's delivery skills.

## Claude Code agents

After Claude Code is installed, start it in the repository root:

```powershell
claude
```

Start the Idea Shaper in the conversation:

```text
/idea-shaper <rough idea>
```

The skill asks about the idea and prepares a draft PRD for human review. See the [product definition workflow](../agents/idea-shaper.md) for the approval gates.

For an approved hardware leaf, the implementation and verification
orchestrators automatically route electronic design work through
`/electronics-design-engineer` and `/electronics-verifier`. The reproducible
checks use `kicad-cli` and the approved non-interactive SPICE simulator when
available; record tool versions and treat missing required tools as blocked.
The current Windows installation is KiCad 10 under
`C:\Program Files\KiCad\10.0`; resolve `bin\kicad-cli.exe` there when it is not
on `PATH`. Electronics sourcing prefers DigiKey, then Mouser. Manufacturing
preparation targets PCBWay first and JLCPCB only as the fallback.
Use `C:\Tools\ngspice\Spice64\bin\ngspice_con.exe` for local automated SPICE
runs. The adjacent `ngspice.exe` is the GUI build; use the console executable
with `-b -n` so batch execution returns a reliable exit code and log.

The local `kicad` MCP provides placement and routing through
`C:\Tools\kicad-mcp`, with FreeRouter 2.2.3 and portable Java 25 under
`C:\Tools`. It is registered for this ELIMS project in Claude Code and in
Codex. Restart the client after configuration changes so its KiCad tools are
loaded. Serialize all board mutations, audit placement before routing, and run
KiCad DRC plus human visual review after routing.

For small interactive chores, start Claude Code on a local Ollama model. The
factory, reviews, and runners keep using Claude; see
[local models](local-models.md).

```powershell
./scripts/claude-local.ps1 -Model qwen3-coder
./scripts/claude-local.ps1 -LocalOnly -Model qwen3-coder   # no cloud inference, MCP, or web tools
```

Run a check with a compact result and the full log kept as evidence, and
compare factory runs before and after a change; see
[factory optimization](factory-optimization.md).

```powershell
uv run python .claude/skills/sw-factory/skills/shared/scripts/run_check.py --name unit -- uv run pytest -q --tb=short
uv run python .claude/skills/sw-factory/skills/shared/scripts/benchmark.py compare baseline.json candidate.json
```

Optional external token tools (RTK, Context Mode) are off by default; see
[external token tools](external-token-tools.md).

```powershell
uv run python .claude/skills/sw-factory/skills/shared/external_tools.py status
uv run python .claude/skills/sw-factory/skills/shared/scripts/external_tools_bench.py outputs
```

## Factory status

Use `/factory-status` for the ELIMS report. The existing `/status` definition
remains available for compatibility, but a client may reserve that name.
Both files must contain the same read-only reporting instructions and tool
permissions. The audit flags a missing or divergent alias as a collision.
Neither command authorizes any action suggested by the report.

## Audit plugin definitions

With the quality dependency group installed (PyYAML), run from the repository root.

```powershell
uv run --group quality python .claude/skills/sw-factory/skills/shared/scripts/audit_skills.py
uv run --group dev --group quality pytest -q .claude/skills/sw-factory/skills/shared/tests/test_audit_skills.py
```

Exit 0 means the static audit found no violations. Exit 1 lists the file and
rule for each finding. The audit reads skill, command and agent definitions
and validates the shared templates. It does not run the definitions.

The local profile uses lowercase hyphenated names up to 64 characters and
nonempty descriptions up to 1024 characters. Chapter skills must specify
their model and invocation flag. The built-in command list and accepted
frontmatter fields are maintained in the audit script.

Reference checks cover declared agent and skill names, local Markdown links
and literal `${CLAUDE_SKILL_DIR}` paths. The audit recognizes direct slash
calls introduced by invoke, call, run, use or continue, including lists.
Review dynamic calls and other prose separately. Static findings do not
establish whether a runtime blocks an invocation.

## Install dependencies

```powershell
uv sync --locked --all-packages --all-extras --group dev --group docs --group quality
npm ci --prefix frontend
Copy-Item .env.example .env
```

## Python tests

```powershell
# Entire Python workspace
uv run pytest

# Required coverage check
uv run pytest --cov --cov-report=term-missing

# CI coverage artifact
uv run pytest --cov --cov-report=xml --cov-report=term-missing

# Individual components
uv run pytest backend/tests
uv run pytest packages/elims-cli/tests
uv run pytest packages/elims-utils/tests
uv run pytest packages/elims-com/tests
uv run pytest packages/elims-database/tests
uv run pytest packages/elims-instruments/tests

# One file or one test
uv run pytest backend/tests/test_items.py
uv run pytest backend/tests/test_items.py::test_name
```

## Package compatibility checks

CI runs these checks for the public packages in addition to the Python tests.

```powershell
# Package tests on Python 3.14 in a temporary environment; .venv is unchanged
uv run --locked --isolated --python 3.14 --all-packages --group dev pytest packages

# Package tests at the lowest declared dependency versions. This rewrites
# uv.lock and .venv, so commit other lockfile changes first and restore after.
uv lock --resolution lowest-direct
uv sync --locked --resolution lowest-direct --group dev --package elims-cli --package elims-com --package elims-database --package elims-instruments --package elims-utils
uv run --no-sync pytest packages
git restore uv.lock
uv sync --locked --all-packages --all-extras --group dev --group docs --group quality

# Public API compatibility of one package against main
uv run --group quality griffe check elims_com --search packages/elims-com/src --against main
```

On pull requests, the `package-api` job runs the Griffe check for all five
packages against the commit the pull request merges into. It fails when a
public object is removed or changed incompatibly, unless the pull-request title
declares a breaking change with `!`.

## Python linting, formatting, and typing

```powershell
uv run ruff check backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills
uv run ruff check --fix backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills
uv run ruff format --check backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills
uv run ruff format backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills

uv run mypy backend/app packages/elims-cli/src packages/elims-utils/src packages/elims-com/src packages/elims-database/src packages/elims-instruments/src
```

## Backend development

```powershell
uv run --package elims-backend uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Useful endpoints:

- API: <http://localhost:8000>
- OpenAPI: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>
- Readiness: <http://localhost:8000/ready>
- Metrics: <http://localhost:8000/metrics>

## Database migrations

Run Alembic commands from `backend/`. Alembic reads the backend settings, and `backend/` has no `.env` file, so set `ENVIRONMENT` first:

```powershell
Set-Location backend
$env:ENVIRONMENT = "development"
uv run alembic current
uv run alembic history
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic check
uv run alembic revision --autogenerate -m "describe change"
uv run alembic revision -m "describe change"
Set-Location ..
```

Review generated migrations and their data-loss implications before applying them. `alembic check` fails when the models and the migrations differ; the backend test suite runs it as well.

## Frontend development

```powershell
npm --prefix frontend run dev
npm --prefix frontend run build
npm --prefix frontend run lint
npm --prefix frontend run format
```

## Frontend tests

```powershell
npm --prefix frontend run test
npm --prefix frontend run test:watch
npm --prefix frontend run test:coverage

npm --prefix frontend exec playwright install chrome
npm --prefix frontend run test:e2e
npm --prefix frontend run test:e2e:ui
npm --prefix frontend exec playwright test tests/e2e/home.spec.ts
npm --prefix frontend exec playwright test --headed
npm --prefix frontend exec playwright show-report
```

## Documentation

```powershell
# Aggregate site
uv run mkdocs build --strict
uv run mkdocs serve

# Deployable components
uv run mkdocs build --strict --config-file backend/mkdocs.yml
uv run mkdocs build --strict --config-file frontend/mkdocs.yml

# Python packages
uv run mkdocs build --strict --config-file packages/elims-cli/mkdocs.yml
uv run mkdocs build --strict --config-file packages/elims-utils/mkdocs.yml
uv run mkdocs build --strict --config-file packages/elims-com/mkdocs.yml
uv run mkdocs build --strict --config-file packages/elims-database/mkdocs.yml
uv run mkdocs build --strict --config-file packages/elims-instruments/mkdocs.yml
```

## Markdown and YAML

```powershell
npm --prefix frontend exec markdownlint-cli2 --config ../.markdownlint-cli2.jsonc '../docs/**/*.md' '../backend/docs/**/*.md' '../frontend/docs/**/*.md' '../packages/*/docs/**/*.md'

uv run --group quality yamllint .github config compose.yml compose.traefik.yml compose.production.yml mkdocs.yml backend/mkdocs.yml frontend/mkdocs.yml packages
```

## Build Python packages

```powershell
uv build --all-packages
uv run --locked python scripts/check_wheels.py

uv build --package elims-cli
uv build --package elims-utils
uv build --package elims-com
uv build --package elims-database
uv build --package elims-instruments
```

Build artifacts are written to `dist/`. `scripts/check_wheels.py` expects
exactly one wheel per public package under `dist/`, so delete wheels from
earlier builds before running it. It checks that each wheel ships `py.typed`
and the license file, then type-checks the public imports from a clean
environment.

## ELIMS CLI

```powershell
uv run elims --help
uv tool install ./packages/elims-cli
uv tool install --force ./packages/elims-cli
elims --help
uv tool uninstall elims-cli
```

## Docker development stack

```powershell
docker compose config
docker compose config --services
docker compose config --profiles
docker compose build
docker compose --env-file .env up --build
docker compose --env-file .env up --build -d --wait
docker compose ps
docker compose logs --follow
docker compose logs --follow backend
docker compose stop
docker compose down
```

This destructive variant also removes local database and observability volumes:

```powershell
docker compose down --volumes
```

## Observability

```powershell
docker compose --env-file .env --profile observability up --build -d --wait
docker compose logs --follow prometheus grafana
```

- Frontend: <http://localhost:8080>
- Backend: <http://localhost:8000>
- Grafana: <http://localhost:3000>
- Prometheus: <http://localhost:9090>

## Local Traefik proxy

```powershell
docker compose -f compose.yml -f compose.traefik.yml --env-file .env up --build -d --wait
```

The proxy listens on <http://localhost:8088>.

## Disposable smoke test

The smoke test exercises the API through the Nginx proxy and checks how Nginx serves the built frontend.

```powershell
docker compose --env-file .env.example -p elims-smoke up --build -d --wait --wait-timeout 120
python scripts/smoke.py
docker compose --env-file .env.example -p elims-smoke logs --tail=100
docker compose --env-file .env.example -p elims-smoke down --volumes
```

## Production Compose

`compose.production.yml` is standalone and must not be merged with the development Compose file.

```powershell
$env:BACKEND_IMAGE = "ghcr.io/owner/repository-backend@sha256:..."
$env:FRONTEND_IMAGE = "ghcr.io/owner/repository-frontend@sha256:..."
$env:DATABASE_URL = "mysql+aiomysql://..."
$env:DOMAIN = "elims.example.com"
$env:ACME_EMAIL = "admin@example.com"

docker compose -f compose.production.yml config
docker compose -f compose.production.yml up -d --wait
```

Use only reviewed image digests and production secrets supplied outside version control.

## Pre-commit

```powershell
uv run --group quality pre-commit install
uv run --group quality pre-commit run
uv run --group quality pre-commit run --all-files
uv run --group quality pre-commit autoupdate
```

The staged-secrets hook runs the pinned Gitleaks image and requires a running Docker engine.

## Security checks

```powershell
uv audit
npm audit --prefix frontend --audit-level=high

docker run --rm -v "${PWD}:/repo:ro" aquasec/trivy:0.76.2 fs /repo --severity HIGH,CRITICAL --exit-code 1 --scanners vuln,secret,misconfig

docker run --rm -v "${PWD}:/repo:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 git /repo --redact

uvx 'zizmor==1.32.0' --offline --format=plain .

# OSV-Scanner is initially a non-blocking CI pilot. It scans resolved lockfiles
# recursively through the pinned reusable workflow in security.yml.
```

## Infrastructure checks

```powershell
docker run --rm -v "${PWD}:/repo:ro" -w /repo rhysd/actionlint:1.7.12 -color

docker run --rm -v "${PWD}:/repo:ro" -w /repo hadolint/hadolint:v2.15.1 hadolint backend/Dockerfile frontend/Dockerfile
```

## GitHub CLI

```powershell
gh auth status
gh auth login
gh workflow list
gh run list
gh run view --log
gh pr list
gh issue list
```

These commands require Git, an initialized repository, a configured remote, and GitHub authentication.

## Complete local verification

```powershell
uv run ruff check backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills
uv run ruff format --check backend packages scripts docs/hooks.py .claude/skills/sw-factory/skills
uv run mypy backend/app packages/elims-cli/src packages/elims-utils/src packages/elims-com/src packages/elims-database/src packages/elims-instruments/src
uv run pytest --cov --cov-report=term-missing
uv build --all-packages
uv run python scripts/check_wheels.py
uv run mkdocs build --strict

npm --prefix frontend run lint
npm --prefix frontend run test:coverage
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

The full-stack, security, and infrastructure CI jobs provide additional evidence beyond this sequence.
