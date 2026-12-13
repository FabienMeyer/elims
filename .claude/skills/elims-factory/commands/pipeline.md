---
description: Show the ELIMS software-factory board (chapters 01-08) for the current branch
allowed-tools: Bash(uv run --no-project --quiet python .claude/skills/elims-factory/skills/shared/hooks/elims_factory.py pipeline)
---

Run:

```text
uv run --no-project --quiet python .claude/skills/elims-factory/skills/shared/hooks/elims_factory.py pipeline
```

Show the output as-is in a code block. Then add, in at most three lines:

- the skill to run next for the current chapter (from `.claude/skills/elims-factory/skills/`),
- the human or independent gate that must pass first,
- any warning the board printed.

Do not mutate GitHub or the worktree.
