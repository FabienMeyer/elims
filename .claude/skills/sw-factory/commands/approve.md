---
description: Record your approval of ELIMS artifacts (PRD or definition package) and show the next step
argument-hint: "<artifact path> [more paths] [--gate-pr <number>] [--by <login>]"
disable-model-invocation: true
allowed-tools: Bash(uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py:*)
---

I, the human owner, approve these ELIMS artifacts: `$ARGUMENTS`

This command is my explicit approval. Only I can start it; you must never run
it or `flow.py approve --apply` on your own initiative.

In strict mode, require the approval PR number and my GitHub login.
Use `--gate-pr <number> --by <login>` in both invocations. The PR must
be opened by a different account so I can review the final head.

1. Plan the approval:
   `uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py approve $ARGUMENTS`
   If it prints `blocked:`, show the reason and stop. A specification is
   approved together with its ADR or no-ADR assessment (definition approval).
2. Show the planned changes in at most five lines.
3. Apply it:
   `uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py approve $ARGUMENTS --apply`
   The delivery-gate guard shows a permission prompt. My click on that prompt
   confirms the approval.
4. If a gate PR is specified, tell me to commit the final files on that PR,
   review its exact head, and verify the record with `flow.py gate-record <path>`.
   Do not repeat the approval command while GitHub approval is pending.
   Otherwise run `uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py next`
   and give me the next command.

Do not commit, push, or start the next skill. Do not change any other file.
Strict planning requires a separate owner gate on the reviewed issue plan.
Follow docs/operations/authentication.md before resuming publication.
