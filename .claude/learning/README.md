# Workflow learning

The workflow improves itself from evidence, with a human in the loop.

1. **Observe.** For every required review finding, the reviewer adds a line to
   an `elims-observation` block: a stable pattern key and the lesson that would
   have prevented it. A human override of an `[AGENT-DECISION]` at the approval
   gate is recorded with class `override`.
2. **Record.** The AFK delivery runner stores the observations of each leaf in
   `observations/ISSUE-<n>.jsonl` with the chapter evidence. The product
   workflow writes `observations/<PRD-ID>.jsonl`.
3. **Learn.** Every week, `ELIMS learn` runs
   `.claude/skills/elims-factory/skills/shared/scripts/learn.py`. A pattern seen for three different
   issues or PRDs, or overridden by the human twice, becomes a lesson candidate.
   The workflow opens a pull request that adds the candidates to `lessons.md`.
4. **Adopt.** Merging the pull request adopts the lessons. Agents read
   `lessons.md` before shaping, implementing, and reviewing, and prefer its
   lessons when they take an autonomous decision.

Learning runs no Claude session, so it uses none of the plan. Keep
`lessons.md` short: `learn.py` warns above 30 active lessons, because every
session reads the file.

Run it locally:

```powershell
uv run python .claude/skills/elims-factory/skills/shared/scripts/learn.py
uv run python .claude/skills/elims-factory/skills/shared/scripts/learn.py --write
```
