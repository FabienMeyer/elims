# Configure ELIMS

Use this section to configure a development environment, an application
component, or a deployed ELIMS stack.

## Start locally

Copy the safe development defaults and start the stack:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The root `.env` file configures the Compose stack. Do not commit it. Use
`.env.example` for safe development defaults and `.env.production.example` as
the production starting point. Supply production secrets outside version
control.

## Configuration areas

| Area | Use it for |
| --- | --- |
| [Backend configuration](components/backend/configuration.md) | Runtime environment variables, database access, proxy headers, and backend settings |
| [Frontend configuration](components/frontend/configuration.md) | Build-time client configuration and public values |
| [Deployment and recovery](operations/deployment.md) | Compose overlays, production startup, rollback, and recovery |
| [Authentication](operations/authentication.md) | Authentication and authorization requirements |
| [Observability](operations/observability.md) | Prometheus, Grafana, and the observability profile |
| [Command reference](operations/command-reference.md) | Exact setup, test, build, Docker, and release commands |

Package-specific configuration and usage are documented under
[Packages](packages/index.md).

## Configuration ownership

- Root stack settings belong in `.env.example`,
  `.env.production.example`, and the Compose files.
- Backend settings belong in `backend/docs/configuration.md` and the backend
  settings implementation.
- Frontend settings belong in `frontend/docs/configuration.md` and its
  validated build-time environment definition.
- Package settings belong in the owning package documentation.
- Infrastructure configuration belongs in `config/` and its applicable
  operations guide.

Every new setting needs validation, a safe default where possible, and
documentation in its owning area.
