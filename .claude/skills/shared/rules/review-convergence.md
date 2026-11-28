# Review convergence

Independent review finds material delivery risk; it is not another shaping
phase. Apply the baseline checks required by the invoking skill, then deepen
review only for risks present in the artifact or change.

## Materiality threshold

A required finding needs evidence of at least one of these conditions:

- approved behavior is missing, incorrect, contradictory, or unverifiable;
- an accepted architecture constraint or component boundary is violated;
- security, privacy, accessibility, data integrity, migration, rollback,
  concurrency, hardware safety, or operational recovery has a concrete gap;
- a reproducible defect, unsafe failure path, unsupported production change,
  or material maintainability problem remains;
- an unresolved assumption can change behavior, safety, scope, architecture,
  or the ability to verify the result.

Wording preferences, speculative future flexibility, equivalent design
preferences, and improvements without a concrete current impact are optional.
They never prevent a pass or force another review cycle.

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

A repeated optional observation stays optional. A review passes when no
required finding remains; optional findings and diagnostic drift do not create
another mandatory loop.

## Circuit breaker

Do not repeat an unchanged correction loop indefinitely. Stop the current
orchestrator and request one human decision when:

- the same material finding remains after two correction attempts;
- independent reviewers still disagree after each supplies reproducible
  evidence against the same approved criterion;
- the correction would change a frozen upstream decision; or
- the evidence required to decide the finding is unavailable in the current
  environment.

Report the finding, attempted corrections, competing evidence, recommended
decision, and consequence of each available choice. A human decision can
restart the affected phase; it does not waive any invalidated downstream gate.
