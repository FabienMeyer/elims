---
description: Plan an unattended Ch.05 to Ch.08 delivery run for one labelled leaf issue
argument-hint: "<issue number>"
allowed-tools: Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/afk_delivery.py:*), Bash(uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py leaf:*)
---

Plan the AFK delivery of leaf issue `$ARGUMENTS`.

1. Run `uv run python .claude/skills/elims-factory/skills/shared/scripts/flow.py leaf $ARGUMENTS` and
   show the branch, risk, and resolved PRD, specification, and architecture
   result. If it prints `blocked:` or the issue has no `rdy-to-implement`
   label, explain why and stop.
2. Run `uv run python .claude/skills/elims-factory/skills/shared/scripts/afk_delivery.py --issue $ARGUMENTS --dry-run`
   and summarize the chapters and GitHub operations it plans.
3. Give me the command to start the run in a separate terminal:

   ```text
   uv run python .claude/skills/elims-factory/skills/shared/scripts/afk_delivery.py --issue $ARGUMENTS --publish
   ```

   Say that `--publish` lets the runner push, open the draft pull request, mark
   it ready, and move Project status between chapters, and that without it the
   run stays local. Mention that adding `rdy-to-implement` on GitHub starts the
   same run in CI.

Do not start the run yourself.
