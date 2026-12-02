# Development and checks

The repository uses uv for the Python workspace and npm for the frontend. The canonical verification commands are defined in `.github/workflows/ci.yml`.

Run focused checks while developing, then run the complete relevant CI jobs before approval. Documentation must build in strict mode at the root and for every affected component.

The [command reference](command-reference.md) lists the supported commands by tool and workflow.

## Continuous integration

`.github/workflows/ci.yml` runs on pull requests, on pushes to `main`, and inside
the release workflow. A `changes` job reads the files of a pull request and runs
only the jobs they affect: `typecheck`, `test`, and `build` for Python code;
`packages` for the public packages; `backend-mariadb` for the backend;
`frontend` for the frontend; `stack` and `docker-package` for anything that ends
up in an image; and `docs` for documentation. `lint` and `infrastructure` always
run. Pushes to `main`, release runs, and changes under `.github/` run every job.
A new push to a pull request cancels its outdated run.

`.github/workflows/pr-title.yml` checks the Conventional Commit title and, unless
the title declares a breaking change with `!`, rejects breaking changes to the
public package APIs. Editing the title re-runs only these checks.

Require these checks in branch protection: `ci-ok` (it fails when any CI job
fails and passes when a job was skipped because its area did not change),
`pull-request-title`, and `package-api`.
