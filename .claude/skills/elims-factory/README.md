# elims-factory plugin

The ELIMS software factory, packaged as a Claude Code plugin that lives in this
repository at `.claude/skills/elims-factory/`.

## Contents

| Path | What it holds |
| --- | --- |
| `skills/0N-*` | The gated delivery skills, Chapters 01 to 08 |
| `skills/shared/` | Rules, templates, hooks, runner scripts, and their tests |
| `skills/build-fix`, `skills/stack-review` | Helper skills adapted from everything-claude-code |
| `commands/` | `/approve`, `/accept`, `/next`, `/status`, and the other factory commands |
| `agents/` | `backend-reviewer`, `frontend-reviewer`, `build-error-resolver` |
| `hooks/hooks.json` | Formatters, config protection, frontend type check, gate notifications |

## How it loads

- **Interactive sessions in this repository:** Claude Code loads the folder as a
  skills-directory plugin (`elims-factory@skills-dir`) after you accept the
  workspace trust dialog. `.claude/settings.json` enables it. No install step.
- **Headless runner sessions:** `afk_delivery.py` and
  `start-afk-implementation.ps1` pass `--plugin-dir`, because `-p` sessions do
  not load project plugins.
- **Other repositories:** the root `.claude-plugin/marketplace.json` lists the
  plugin, so `/plugin marketplace add FabienMeyer/elims` followed by
  `/plugin install elims-factory@elims` installs it elsewhere.

Skills keep their short names: `/idea-shaper` and `/approve` work, and so do
`/elims-factory:idea-shaper` and `/elims-factory:approve`.

## Safety hooks stay in project settings

The delivery-gate guard (`guard_gated_mutations.py`), the MCP guard
(`guard_mcp.py`), and the status line stay registered in
`.claude/settings.json`. They point at this folder, but they do not depend on
the plugin being loaded, so the gates stay closed if the plugin fails to load.

## Hooks adapted from everything-claude-code

- `protect_config.py` (PreToolUse) blocks edits that change `biome.json`,
  `ruff.toml`, `mypy.ini`, `.coveragerc`, or the `[tool.ruff]`, `[tool.mypy]`,
  and `[tool.coverage.report]` tables of `pyproject.toml`. Start the session
  with `ELIMS_ALLOW_CONFIG_EDITS=1` when a human wants Claude to change them.
- `frontend_typecheck.py` (Stop) runs `tsc -b` once when the response changed
  frontend TypeScript files and returns type errors to Claude.

## Attribution

The adapted hooks, agents, skills, the backend review checklist, and the React
accessibility patterns are rewritten from
[everything-claude-code](https://github.com/affaan-m/everything-claude-code),
MIT License, Copyright (c) 2026 Affaan Mustafa, at commit `4adeee6`.
