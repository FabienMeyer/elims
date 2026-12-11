# Review convergence

Independent review finds material delivery risk; it is not another shaping
phase. Apply the baseline checks required by the invoking skill, then deepen
review only for risks present in the artifact or change.

Good enough is the goal, not perfect. A phase passes when the approved behavior
works and the safety floor holds. Other real improvements become follow-up
issues and are done later.

## Materiality threshold

A required finding needs evidence of at least one of these conditions:

- approved behavior is missing, incorrect, contradictory, or unverifiable;
- an accepted architecture constraint or component boundary is violated;
- security, privacy, accessibility, data integrity, migration, rollback,
  concurrency, hardware safety, or operational recovery has a concrete gap;
- a reproducible defect in approved behavior, an unsafe failure path, or an
  unsupported production change remains;
- an unresolved assumption can change behavior, safety, scope, architecture,
  or the ability to verify the result.

Wording preferences, speculative future flexibility, equivalent design
preferences, and improvements without a concrete current impact are optional.
They never prevent a pass or force another review cycle.

## Finding classes and follow-ups

Classify each finding as `required`, `follow-up`, or `optional` before
assigning severity. Severity communicates impact; the class controls the gate.

- `required`: meets the materiality threshold above. `critical`, `high`, and
  `medium` findings are required. Correct it in the current work or resolve it
  through the autonomous-decision rule or the applicable human gate.
- `follow-up`: a concrete improvement with current evidence that does not meet
  the threshold: maintainability or duplication that does not break approved
  behavior, a test beyond the evidence contract, an edge case outside the
  approved criteria, a small refactor, documentation polish, or a performance
  gain without an approved threshold. It never blocks a pass and never starts a
  correction cycle.
- `optional`: a wording preference, speculative flexibility, or an improvement
  without a concrete current impact. Mention it at most once; do not record it.

When in doubt between required and follow-up, ask: "Does the approved behavior
fail, or does the safety floor break, without this change?" If not, it is a
follow-up. A security or data-integrity gap under the threshold is required.

Report follow-ups in one fenced block, one JSON object per line, with the
issue-convention type and the specification component names:

````text
```elims-follow-up
{"title": "Short imperative title", "type": "refactor", "components": ["backend"], "finding": "What and where, with evidence.", "why_not_blocking": "Why the approved behavior still works.", "suggestion": "Proposed change.", "reviewer": "code-reviewer"}
```
````

`type` is one of `bug`, `refactor`, `maintenance`, `documentation`,
`security`, `performance`, or `migration`. Orchestrators copy their reviewers'
follow-up blocks unchanged into their result and never send a follow-up back
for correction. The AFK delivery runner opens one GitHub issue per follow-up
(labels `follow-up`, its type, and its areas) and lists them on the leaf. In an
interactive run, give the human
`follow_ups.py --from <report> --repo <owner/repository> --source <issue>`.
A follow-up issue has no `rdy-to-implement`; it enters the workflow after
human triage, like any idea.

## Learning observations

The workflow learns from repeated findings and overridden agent decisions (see
`.claude/learning/README.md`). For every required finding, add one line to an
`elims-observation` block. Name the recurring pattern with a short, stable,
kebab-case key, and state the lesson that would have prevented it:

````text
```elims-observation
{"pattern": "frontend-missing-error-state", "class": "required", "phase": "code-review", "components": ["frontend"], "lesson": "Specify and test the error state of every view that calls the backend."}
```
````

Reuse a pattern key from `.claude/learning/lessons.md` when one applies. Add a
follow-up to the block only when it shows a recurring pattern. Orchestrators
copy observation blocks unchanged into their result. Never put secrets,
personal data, or credentials in an observation.

## Adaptive depth

Always check correctness, traceability, scope, and the applicable safety floor.
Add deeper lenses only when the evidence warrants them:

- public contracts or compatibility: consumers, versioning, and migration;
- persistence or destructive operations: integrity, recovery, and rollback;
- async, concurrency, or distributed behavior: ordering, races, retries, and
  resource limits;
- trust boundaries: authentication, authorization, validation, privacy, and
  sensitive-data exposure;
- performance or operations: measured load, failure diagnosis, observability,
  and degraded behavior;
- hardware: electrical safety, component limits, manufacturing, and recovery.

State which additional lenses were applied and why. Do not run every lens by
default.

## Re-review

On a correction pass, verify the prior required findings, changed material, and
directly affected surfaces. Report a new required finding only when it is
material under this rule and supported by evidence. Do not reopen accepted
decisions or expand the target to unrelated cleanup.

A repeated follow-up or optional observation keeps its class. A review passes
when no required finding remains; follow-up and optional findings and
diagnostic drift do not create another mandatory loop.

Perform one complete review. After a correction, re-review the prior required
findings, changed material, and directly affected surfaces. Stop with `pass` as
soon as no required finding remains.

## Round limit

A failure that passes on an unchanged rerun is flaky, not a finding: follow
`flaky-tests.md` and do not count a round for it.

A phase may run at most five correction rounds without a human. A round is one
correction followed by its re-review. Count rounds in the workflow record, the
traceability matrix correction log, or the run manifest.

- From the second round, re-check each remaining required finding against the
  threshold and reclassify every finding that is not a failure of approved
  behavior or a safety-floor gap as a follow-up.
- When a required finding has more than one valid resolution, apply
  `autonomous-decisions.md`: take the recommended resolution when the decision
  is not risky, and record it.
- After the fifth round, or earlier when a circuit-breaker condition below
  applies, stop and request one human decision.

## Circuit breaker

Do not repeat an unchanged correction loop. Stop the current orchestrator and
request one human decision when:

- the same material finding remains after three correction attempts, or after
  two when its next resolution is a risky decision under
  `autonomous-decisions.md`;
- independent reviewers still disagree after each supplies reproducible
  evidence against the same approved criterion;
- the correction would change a frozen upstream decision; or
- the evidence required to decide the finding is unavailable in the current
  environment.

Report the finding, attempted corrections, competing evidence, recommended
decision, and consequence of each available choice. A human decision can
restart the affected phase; it does not waive any invalidated downstream gate.
