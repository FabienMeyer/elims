---
description: Record your approval of ELIMS artifacts (PRD or definition package) and show the next step
argument-hint: "<artifact path> [more paths]"
disable-model-invocation: true
allowed-tools: Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py:*)
---

I, the human owner, approve these ELIMS artifacts: `$ARGUMENTS`

This command is my explicit approval. Only I can start it; you must never run
it or `flow.py approve --apply` on your own initiative.

1. Plan the approval:
   `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py approve $ARGUMENTS`
   If it prints `blocked:`, show the reason and stop. A specification is
   approved together with its ADR or no-ADR assessment (definition approval).
2. Show the planned changes in at most five lines.
3. Apply it:
   `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py approve $ARGUMENTS --apply`
   The delivery-gate guard shows a permission prompt. My click on that prompt
   confirms the approval.
4. Run `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py next` and give me the
   exact next command on its own line, ready to copy.

Do not commit, push, or start the next skill. Do not change any other file.
After a definition approval, remind me to merge the approved package to
`main`: the ELIMS planning workflow then reviews, plans, publishes, and starts
delivery on its own. An issue plan needs no separate approval; `/approve` of a
plan remains possible when I plan locally.
