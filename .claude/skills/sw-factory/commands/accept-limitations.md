---
description: Accept the limitations that stopped a verified leaf in Chapter 6, so that its delivery can continue
argument-hint: "<leaf issue number> <your reason>"
disable-model-invocation: true
allowed-tools: Bash(uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py accept-limitations:*)
---

I, the human owner, want to decide on the Chapter 6 limitations of a leaf: `$ARGUMENTS`

The first word is the issue number. The rest is my reason, in my own words.
Only I can start this command; you must never run
`flow.py accept-limitations --apply` on your own initiative.

1. Plan it: `uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py accept-limitations --issue <number>`.
   If it prints `blocked:`, show the reason and stop.
2. Show me every limitation word for word, and say in one line each what it
   means for the product. Do not recommend accepting a limitation that hides
   missing evidence or a defect; say so plainly instead.
3. If I gave no reason, ask me for one and stop. Never write the reason yourself.
4. When `ELIMS_AUTHENTICATED_GATES=1`, require my GitHub login and the separate
   decision review PR described in docs/operations/afk-implementation.md.
   Append `--gate-pr <number> --by <login>` to the apply command. Never infer
   approval from the PR number. Apply it with my reason and the `receipt:` value that the plan printed:
   `uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py accept-limitations --issue <number> --reason "<my reason>" --expect <receipt> --apply`.
   The delivery-gate guard shows a permission prompt; my click confirms.
5. Give me the printed `next:` instruction on its own line. Do not run it.

To reject the limitations, I do not use this command: I delete the leaf branch,
fix the cause, and re-run the delivery from Chapter 5.
