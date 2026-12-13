---
name: build-fix
description: Make failing ELIMS build, type, or lint checks pass with the smallest change and no behavior change. Use when ruff, mypy, tsc, Biome, or the Vite build is red.
argument-hint: "[check or paths, optional]"
disable-model-invocation: false
model: sonnet
---

# Build fix

Use the `build-error-resolver` agent to make the failing checks pass.

1. Find the failing check. Use `$ARGUMENTS` when it names a check or paths.
   Otherwise run the core checks from `CLAUDE.md` and, for frontend changes,
   `npx biome check .` and `npx tsc -b --pretty false` from `frontend/`.
2. Pass the failing command and its output to `build-error-resolver`.
3. Rerun the failing check. Report the result, every file that changed, and any
   error that remains.

A failing test is not a build error. Report it and leave the fix to the owning
delivery skill (`/tdd-engineer`, `/implementation-engineer`, or
`/diagnostic-engineer`).

Inside an AFK runner session, change only the files that the current chapter
owns.
