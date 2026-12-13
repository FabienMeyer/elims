---
description: Explain why the ELIMS delivery-gate guard blocked or asked about a command
argument-hint: "[command to test]"
allowed-tools: Bash(uv run --no-project --quiet python .claude/skills/elims-factory/skills/shared/hooks/elims_factory.py gate:*)
---

Explain an ELIMS delivery-gate decision.

Command to test: `$ARGUMENTS`

- If a command is given, test it without running it:
  `uv run --no-project --quiet python .claude/skills/elims-factory/skills/shared/hooks/elims_factory.py gate -- <command>`
- If no command is given, use the most recent `ELIMS gate:` decision in this
  session.

Then answer in this order:

1. The decision (`deny`, `ask`, or `allow`) and the guard rule that produced it,
   with the line in `.claude/skills/elims-factory/skills/shared/hooks/guard_gated_mutations.py`.
2. Which ELIMS gate it protects, from `CLAUDE.md` and
   `docs/contributing/issues-and-branches.md`.
3. What the human must do, or the allowed alternative for the agent
   (for example, push a work branch instead of `main`).

Never suggest a way around the guard, and do not run the command itself.
