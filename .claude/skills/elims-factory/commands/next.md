---
description: Show the pending ELIMS gate or the exact next command, with resolved paths
argument-hint: "[PRD id or path]"
allowed-tools: Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py next:*)
---

Run `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py next $ARGUMENTS`.

Answer in at most three lines:

- the pending human gate, if `gate` is not null;
- the exact next command on its own line in a code block, ready to copy;
- one sentence on what that step produces.

Do not run the next command yourself.
