# Autonomous decisions

Ask the human only for decisions that are risky. Decide the others yourself
with the recommended choice, record each one, and continue. The human sees every
recorded decision at the next human gate and may overturn it.

## Recommend first

For every open question, list the viable options and name one recommended
choice with a short reason. Prefer, in this order:

1. an accepted ADR, an approved artifact, or an existing pattern in the
   repository;
2. a lesson in `.claude/learning/lessons.md`;
3. the smallest choice that satisfies the approved behavior and is easy to
   reverse.

## Risky decisions: ask the human

A decision is risky, and needs the human, when the choice:

- changes the product scope, the users, the outcome, or the success measures,
  or selects which candidate outcome of a decomposition comes first when the
  candidates differ in user value;
- affects security, privacy, authentication, authorization, or secrets;
- affects data integrity, persistence format, migration, deletion, or rollback;
- breaks or changes a public contract: an API, a CLI, a file format, or a
  package interface that another component or user consumes;
- affects hardware or electrical safety, or physical equipment;
- adds or replaces a dependency, vendor, service, licence, or cost;
- changes deployment, infrastructure, or operations;
- contradicts an accepted ADR, an approved artifact, or a lesson;
- lowers a workflow profile, evidence contract, or gate; or
- is costly to reverse, or you cannot name how to reverse it.

When in doubt, the decision is risky.

## Decide the others

Decide every decision that is not risky: for example names, messages, default
values, view states, an edge case with an obvious answer, an internal
structure, a test seam, the use of an existing dependency, a no-ADR assessment
that follows accepted ADRs, or an ADR alternative that reuses the current
stack. Record it in the artifact that the decision shapes, in a
`Decisions` or `Agent decisions` section, and in the workflow record or
traceability matrix:

```text
[AGENT-DECISION] D-<n>: <question>
- Options: <option A>; <option B>
- Choice: <recommended option>
- Reason: <precedent or lesson that supports it>
- Reversal: <what it costs to change later>
```

A recorded decision is a premise for the next phases, not an approval. Never
write approval metadata, move artifacts, or skip a human gate because a
decision was made autonomously.

## At the human gate

Present every `[AGENT-DECISION]` of the artifacts under approval in one list
before the approval command. When the human overturns one, apply the human's
choice, mark the decision `[HUMAN-OVERRIDE]` with the new choice, re-run the
affected phases, and add an `elims-observation` line with class `override`
(see `review-convergence.md`) so that the workflow learns the preference.

## Limits

- Shaping and correction loops follow the five-round limit of
  `review-convergence.md`.
- Ask the human in one grouped message with your recommendation for each
  risky question, not one question at a time.
- Without a human present (AFK), stop with a blocked verdict at the first risky
  decision and state it with your recommendation.
