---
description: After a recorded human-accepted result, move the leaf to Ready to merge and let CI merge it
argument-hint: "<pull request number>"
disable-model-invocation: true
allowed-tools: Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py accept:*)
---

I, the human owner, accept pull request `$ARGUMENTS` for merge.

This command is my explicit acceptance decision. Only I can start it; you must
never run `flow.py accept --apply` on your own initiative.

1. Plan it: `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py accept --pr $ARGUMENTS`.
   It requires a `human-accepted` result recorded by `/acceptance-result-recorder`
   in the traceability matrix. If it prints `blocked:`, show the reason and stop.
2. Apply it: `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py accept --pr $ARGUMENTS --apply`.
   The delivery-gate guard shows a permission prompt; my click confirms.
3. Tell me in one line that the merge workflow squash-merges the pull request
   when CI passes on the accepted head commit.

Do not merge yourself.
