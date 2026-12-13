---
description: Show where ELIMS stands, what needs you, and the next task
allowed-tools: Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/status.py:*)
---

Run `uv run python .claude/skills/elims-factory/skills/shared/scripts/status.py`.

Answer in this shape, in at most ten lines:

1. **Now:** the single most urgent item. Take the first "Needs you" item, or
   else the first "Next tasks" item. If it is a question, quote it and ask me
   for the answer. If it has a command, give the command on its own line in a
   code block, ready to copy.
2. **Also waiting for you:** the other "Needs you" items, one line each.
3. **Agents working:** one line with the count and the leaf numbers.

Do not run any command from the report yourself.
