# AFK implementation workflow

The AFK launcher runs one approved leaf issue through Chapter 5:

```text
TDD -> Green implementation -> Refactor -> Code review
```

Each phase uses its dedicated fresh-context agent. The implementation
orchestrator owns sequencing, correction loops, traceability, and the
`implementation-complete` result. Chapters 6–8 run through their own
orchestrators:

```text
Technical verification -> Agent system validation
-> Technical documentation -> Human E2E acceptance
```

## Prerequisites

- Claude Code must be installed and authenticated.
- The launcher uses `claude` on `PATH` or the native Windows installation in `%USERPROFILE%\.local\bin`.
- The leaf issue, PRD, specification, and architecture result must satisfy every approval gate required by `/implementation-orchestrator`.
- The exact leaf issue must have the `rdy-to-implement` label. The label is verified on the authoritative GitHub issue through `gh issue view`. A local issue file or plan metadata is not evidence.
- The PRD, specification, architecture result, ELIMS skills, and `.claude/settings.json` must be committed at the base revision. The run uses only committed content.
- `uv` must be on `PATH`. The launcher runs `uv sync --locked` in the worktree, so `uv.lock` must match `pyproject.toml` at the base revision.
- Run the launcher from the repository root.

## Start a run

```powershell
.\.claude\skills\05-implementation-orchestrator\scripts\start-afk-implementation.ps1 `
  -Issue 42 `
  -Branch "feat/42-backend-example-outcome" `
  -Prd "docs/product/requirements/approved/example.md" `
  -Specification "docs/specifications/approved/example.md" `
  -ArchitectureResult "docs/decisions/accepted/example.md"
```

`-Issue` is a GitHub issue number or URL in the current repository. The GitHub CLI must be installed and authenticated. The check is read-only; the launcher never adds the label.

`-Branch` must follow `<type>/<issue-number>-<scope>-<short-slug>` from
`docs/contributing/issues-and-branches.md`, and its issue number must match
`-Issue`.

| Parameter | Default | Purpose |
| --- | --- | --- |
| `-BaseRef` | `origin/main` | Revision that a new work branch starts from. The launcher fetches it first. |
| `-WorktreeRoot` | `<repository>-worktrees` next to the repository | Directory that holds one worktree per leaf. |
| `-InstallFrontend` | off | Also run `npm ci --prefix frontend` in the worktree. Use it when the leaf changes frontend code. |
| `-PrepareOnly` | off | Create or reuse the worktree and install dependencies, then stop before Claude Code starts. |
| `-MaxTurns` | `200` | Maximum Claude Code turns. |

The launcher uses Claude Code auto permission mode and streams JSON events to `artifacts/afk-implementation/`. It does not enable unrestricted permission bypass.

The run stops when independent code review passes, a human decision or
additional authority is required, the maximum turn count is reached, or Claude
Code exits with an error. Continue with
`/verification-and-validation-orchestrator`; the AFK launcher does not cross
the Chapter 5 boundary automatically.

## Safety boundary

The launcher explicitly prohibits merging, pushing, deploying, publishing, changing secrets, accessing production, and mutating external issue trackers. Those actions require separate user authorization. The gate-enforcement hook enforces the GitHub and Git part of this boundary.

## Gate enforcement

The project settings file `.claude/settings.json` registers a `PreToolUse`
hook. Before Claude Code runs a Bash or PowerShell command, the hook
`.claude/skills/sw-factory/skills/shared/hooks/guard_gated_mutations.py` examines the command.
The hook applies to the main session and to every subagent that a skill
starts.

The hook gives one of three results:

| Result | Effect | Commands |
| --- | --- | --- |
| Deny | Claude Code does not run the command. | `gh pr merge` and merge requests through `gh api`; adding, removing, or deleting the `rdy-to-implement` or `auto-merge` label directly; `git push` with `--force`, `--force-with-lease`, `--delete`, `--mirror`, or a `+` or `:` refspec; `git push` to `main` or `master`; `git push` without a refspec from `main`, `master`, or an unknown branch; `gh issue delete` and `gh issue transfer`; `gh repo delete`, `archive`, and `rename`; `gh release delete`; `gh secret` and `gh variable` changes; `gh auth token`. |
| Ask | Claude Code shows a permission prompt. A person must approve the command. | `git push` of a work branch; `gh pr`, `gh issue`, `gh label`, `gh release`, `gh project`, `gh repo`, `gh workflow`, `gh run`, and `gh ruleset` subcommands that change GitHub state; `gh api` requests that use a method other than `GET` or a GraphQL mutation; a Python script started with `--apply` or `--publish`. |
| Allow | Claude Code runs the command without a prompt. | The legacy hook recognizes a narrow publication grant. Hosted model sessions receive no grant. The trusted runner invokes the issue helpers directly. |
| None | The normal permission rules apply. | Read-only commands, such as `gh issue view`, `gh pr view`, and `git status`, and local commands. |

When one command line contains several commands, the strictest result
applies. The hook also examines commands inside `bash -c`, `sh -c`, and
`pwsh -Command`.

The `rdy-to-implement` label remains available through the approved path.
`/github-issue-publisher` applies it with `github_issue.py --apply`, and the
hook asks for approval before that script runs.

### Behavior in an AFK run

An AFK run has no person to answer a permission prompt. Claude Code therefore
refuses every command with the Ask result. Chapter 5 does not need these
commands, except the optional Project status transition from
`Ready to implement` to `Implementation`. Make that transition before you
start the launcher, or let the orchestrator report it as not applied.

### Failure behavior

The hook is fail-closed. If the hook cannot start, exceeds its 15-second
timeout, or fails, Claude Code refuses the command. The hook requires `uv` on
`PATH` and adds approximately 0.1 seconds to each shell command.

### Limits

The hook examines the command text only. It does not detect a program that
starts `git` or `gh` itself, for example `python -c` with `subprocess`. The
hook is a deterministic backstop for the skill instructions. It is not a
sandbox, and it does not replace branch protection or the main-branch
ruleset.

### Change the hook

The tests in `.claude/skills/sw-factory/skills/shared/tests/test_guard_gated_mutations.py`
define the expected result for each command. Add a test case before you
change the command lists. To review or disable hooks in a session, open
`/hooks` in Claude Code.

## Worktrees

Each AFK run works in a dedicated Git worktree for its leaf, at
`<WorktreeRoot>/<branch with / replaced by ->`. The main checkout is not
changed, so unrelated work in it stays out of the diff under review and out
of the review anchor.

The launcher does these steps in order:

1. It verifies the `rdy-to-implement` label and the branch name.
2. It confirms that the skills, the gate hook, and the approved artifacts are
   committed at the revision it will use. If one is missing, it stops before it
   creates a branch or a worktree.
3. It reuses the worktree when it already exists on the same branch. Otherwise
   it adds a worktree for the existing branch, or creates the branch at
   `-BaseRef`.
4. It runs `uv sync --locked` in the worktree, and `npm ci` when you specify
   `-InstallFrontend`.
5. It starts Claude Code in the worktree. The prompt gives the fork point of
   the branch as the review-anchor base.

Run the launcher again with the same `-Branch` to continue an interrupted run.
Independent leaf issues can run in parallel because each one has its own
worktree. Do not start two runs for the same leaf at the same time.

The worktree uses the hook and skills committed on its branch. A change to
`.claude/` in the main checkout has no effect on a worktree until you commit it
and the branch contains it. The launcher warns when the main checkout has
uncommitted changes under `.claude/`.

After the work merges, remove the worktree and the Red-state ref:

```powershell
git worktree remove <worktree path>
git update-ref -d refs/elims/red/<leaf identifier>
```

## AFK delivery: Chapters 5 to 8 in one run

`.claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py` takes one labelled leaf from
Chapter 5 to the human gate. It resolves the approved plan, PRD,
specification, architecture result, risk, and branch from the issue number,
then starts each chapter orchestrator in its own headless Claude Code session:

```text
Ch.05 implementation -> Ch.06 verification and validation -> Ch.07 documentation
  eligible low- or medium-risk trivial/standard change -> Ready to merge -> CI -> merge
  acceptance-required change -> Ch.08 preparation -> ready-for-human-acceptance
```

The runner continues only when a chapter returns its success verdict. On any
other verdict it stops and moves the issue to `Blocked`.

```powershell
uv run python .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py --issue 42 --dry-run
uv run python .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py --issue 42 --publish
```

| Option | Purpose |
| --- | --- |
| `--publish` | The runner commits, pushes, opens the draft pull request, marks it ready, and moves Project status between chapters. Without it, work stays local and the runner prints the planned operations. |
| `--dry-run` | Print every step. Run neither Claude Code nor Git. |
| `--in-place` | Use the current checkout instead of a worktree for a local run. |
| `--max-turns` | Maximum Claude Code turns for each chapter (default `200`). |
| `--permission-mode` | Claude Code permission mode (default `auto`, or `ELIMS_AFK_PERMISSION_MODE`). |

Agents inside the run never push, open pull requests, or change Project status.
The gate hook refuses those commands because no human answers a prompt. The
runner applies them itself; `--publish` and the `rdy-to-implement` label are the
human authorization. Logs and chapter reports are in `artifacts/afk-delivery/<issue>/`.

The delivery, planning and feature runners replace known credential values and
tokens beginning with `ghp_`, `ghs_`, `github_pat_` or `sk-ant-` with `[REDACTED]` in
logs, reports, comments, manifests, receipts and uploaded files. The runner
checks the whole upload directory again after redaction. If a secret remains
or a file cannot be checked, the chapter stops. The workflow uploads files
only after the runner signals a successful scan, even when a chapter blocks.
Treat files left behind after a failed scan as sensitive.

The learning, factory report, status and flow commands also mask these
values in diagnostics and generated output. Project configuration exports
stop if masking would change a value. This prevents a masked placeholder
from becoming a workflow input.

Chapter 6 also writes `ISSUE-<number>-ch06.json` and
`ISSUE-<number>-ch06-assessment.json` under `docs/product/traceability/`. The
assessment checks the approved profile, current policy, verifier independence,
candidate tree, required evidence, commands, artifacts, exceptions, and
limitations. It does not ask for the documentation review or the human
acceptance, because Chapter 7 and the acceptance gate check them later.
Only `high/pass` continues unattended. `medium/escalate` stops for
an explicit human decision (see Accept limitations), while `low/block` stops
for correction. A numeric
confidence percentage is deliberately not used because the evidence categories
are gates, not interchangeable weighted signals.

### Runner module map

The scripts under `skills/shared/scripts/` in the factory plugin separate four responsibilities.

| Module | Responsibility |
| --- | --- |
| `runner_session.py` | Build the client command, capture the stream, classify the outcome and write chapter reports. |
| `runner_gates.py` | Interpret verdicts, evidence decisions and changed paths from supplied values without I/O. |
| `runner_publication.py` | Apply journaled mutations, format stop notes and define the ordered project transitions. |
| `runner_checkpoint.py` | Open a `RunManifest` bound to the leaf, branch, base, policy and artifact hashes. |

Delivery coordinates the four modules. Planning and feature runs share the chapter definition and session runner.
A trusted publisher can import `PublicationRunner` directly without loading the session client.

### Delivery jobs and handoff

Start with the [owner rollout checklist](workflow-reference.md#owner-rollout-checklist)
and [identity settings](authentication.md#configuration-and-rollout).
The hosted workflow requires a maintainer and a run on `main`. Each chapter has a
session job and a publication job. Only the trusted job supplies the commit ID and
the name of the next chapter. The feature path and approved waivers stop after
Chapter 7. Other leaves proceed to the Chapter 8 human gate.

1. The session checks out the event commit with credential persistence disabled.
   The client uses the plugin from that base and works in a separate worktree.
   It has the model credential and read-only access to contents, issues and pull
   requests. It has no automation token.
2. The producer bundles a single-parent candidate snapshot with its receipts.
   A successful Chapter 5 also supplies a single-parent Red snapshot. The upload contains `candidate.bundle`, `outcome.json`, `report.md`
   and `session.jsonl`. The directory is released only after a local scan.
   The artifact name includes the run, attempt and chapter. Retention is seven days.
3. Publication downloads the artifact outside the pinned checkout. It verifies the
   expected issue, chapter, parent, reference, file list, digests and report.
   It scans changed text and the reports again. Digests detect corruption. The
   trusted job resolves the leaf and its policy independently from the base.
4. The publisher inspects Git objects in a temporary bare repository and applies the
   resulting diff to a separate worktree. It runs the base receipt assessors and
   audit before pushing that chapter. Its GitHub credential is confined to the
   trusted job. A new chapter must start from the preceding published head.

**Red evidence and retries.** In split delivery, Chapter 5 records Red with
`--leaf ISSUE-<GitHub issue number>` and the immutable session starting SHA as
`--base`. A fresh retry uses the previous candidate as its Red base. The
review anchor still uses the merge base. Stop for review if no new failing
test can be recorded. A checkpoint that skips Chapter 5 reuses the published
evidence for its exact candidate.

The publisher checks both parents against the session start. It verifies
that the Red snapshot excludes traceability and learning records, changes
only recognized tests against the anchored base, and passes the transport
scan. It reconstructs the same tree in a separate index with trusted commit
metadata. An atomic push publishes the branch and
`refs/elims/red/ISSUE-<number>-<candidate SHA>` together. A retry without a
candidate diff gets a new commit to distinguish attempts. Chapter 6 fetches
that exact ref into `refs/elims/red/ISSUE-<number>`, checks its parent and
uses the matrix to verify the tree and replay the focused test. The trusted
publisher never runs that test. Unsupported atomic pushes, missing references
and mismatched evidence stop delivery. Confirm remote ref support during
hosted qualification before enabling this workflow.

The transport rejects links, unsupported binary files, changes to
`.github/`, Git attributes, submodule configuration, MCP configuration and human
limitation decisions. The current bound is 32 MiB per artifact file and 32 MiB
for the combined changed blobs. Route unsupported changes through owner review.

A failed job or missing download still schedules the publisher after authorization.
It requests `Blocked` and attempts a leaf note even if the Project update fails.
A classified client failure carries only `stop.json` with a bounded reason code. Raw client diagnostics stay out of the handoff. For a saved escalation,
`resume.json` is a hint. The publisher rechecks the pushed receipt, the candidate
and the human decision before continuing. The local CLI keeps its existing
`--publish` and dry-run modes.

Keep Actions disabled until the owner schedules hosted validation. Use synthetic
markers and record only pass/fail results. Confirm issue and plan reads, rejected
writes, failure notifications and the exact checked-out revisions on a test leaf.
Never attach raw environments or credentials to the evidence.

### Accept limitations

A leaf can pass every check and still declare a limitation, for example a
check that does not apply. The runner then commits the verified work to the
leaf branch, pushes it without a pull request, moves the leaf to `Blocked`,
and lists the limitations in a comment on the issue.

- **To accept them**, run `/accept-limitations <issue> <reason>` in Claude Code.
  It shows each limitation and, after your confirmation, adds
  `ISSUE-<number>-limitations.json` to the leaf branch. Your checkout does not
  change. Complete the owner check below before resuming. Delivery continues at Chapter 7 and does not
  repeat Chapters 5 and 6.
- **To reject them**, delete the leaf branch, fix the cause, and re-run the
  delivery. It starts at Chapter 5.

If you re-run the delivery without a decision, it stops again immediately and
uses no Claude session. The decision applies only to the listed limitations,
the exact evidence receipt, and the exact code. If one of them changes, the
decision is not valid. Only the pushed leaf branch counts, and the runner
blocks a chapter whose agents added or changed a decision file. The record
contains the approver name and reason. Automation identities cannot accept
limitations, even in warning mode.

In strict mode, prepare a separate review PR from the saved candidate against
the delivery base before applying the decision. Use a branch such as
`proof/limitations-42` so it cannot be mistaken for the delivery branch.
Pass `--gate-pr <number> --by <owner-login>` to the apply command. Advance the
proof branch to the resulting decision commit. The named gate owner must
approve that PR head or apply a commit-bound `elims-approved` label. Keep
the proof head fixed while the delivery branch advances. Do not merge the
proof PR. Each check compares the canonical decision JSON with the file
changed by that PR and checks the current approval. The PR number alone
does not authorize a waiver. Missing proof warns outside strict mode.

### Documentation and acceptance evidence

Chapter 7 writes `ISSUE-<number>-ch07.json` and
`ISSUE-<number>-ch07-assessment.json` in the same directory. The runner
infers minimum reader-facing deliverables from the implementation paths and
approved change factors. It binds the documentation to the Chapter 6 and final
anchors, checks exact file coverage, requires distinct writer and reviewer
identities plus validation commands, and rejects non-documentation changes. A
`not-applicable` verdict is accepted only when no deliverable is inferred, no
documentation file changed, and the receipt gives a reason.

Chapter 8 uses a structured human-supplied receipt at
`docs/product/traceability/ISSUE-<number>-acceptance.json`. It records the
executor, time, environment, exact candidate commit, every scenario result,
and durable evidence. `/accept` rejects legacy prose containing only the words
`human-accepted`, a receipt for another commit, and missing or non-passing
Chapter 6 or Chapter 7 assessments. The human receipt stays local.
For both leaf and feature acceptance, the command reads assessments and
any required limitation evidence from GitHub at the exact PR head, even
in preview mode. Local assessment files cannot replace missing evidence.
It rechecks the open PR head before each state change.

A `risk:low` or `risk:medium` label waives this
gate only for trivial or standard changes whose approved factors do not
independently require human acceptance. CI and the merge workflow still recheck the exact PR head.

### Durable split-job recovery (opt-in)

Leave `ELIMS_DURABLE_RESUME` unset until hosted qualification confirms that
sessions can read custom refs and only trusted publishers can update them.
With the repository variable set to `1`, the publisher stores redacted
`events.jsonl` on `refs/elims/runs/<issue>` after each chapter. Each update
requires the observed ref tip. Reports stay out of this history. A skipped
session supplies a short pointer to the committed work.

For normal Chapters 5–8, the publisher pushes the candidate, any Chapter 5
Red ref and the publication checkpoint atomically. A stale checkpoint lease
or missing atomic push support stops the push. Restart from Chapter 5 on the
same branch. A matching unfinished attempt and exact published head allow
recovery without another model session. The publisher saves subsequent PR
and Project operations individually. If a remote operation succeeded but
its acknowledgement was lost, verify the PR and Project before retrying.
These external operations are outside the Git transaction.

Before a durable session or publication, the candidate plan, PRD, specification
and architecture must match the pinned main checkout. A mismatch stops
delivery before the model runs or an earlier result is reused.

An absent ref starts a run. Read errors stop delivery. A truncated final
record is discarded with a repair event. Invalid complete lines stop recovery.
After a transient Chapter 6 stop, restart the delivery on the same branch.
Check that Chapter 5 is skipped and Chapter 6 uses the published commit.
If the branch advanced without a checkpoint, reconcile the evidence before
retrying. Disabling the variable leaves stored refs intact.

### Recovery manifest

Each delivery writes append-only events to
`artifacts/afk-delivery/<issue>/events.jsonl` and derives
`run-manifest.json` from them. The identity binds the issue, branch, base,
policy version, workflow profile, risk, and approved artifact hashes. Chapter
checkpoints additionally bind the candidate head and report.

On restart, the runner skips completed chapters whose identity and head
still match. A matching publication checkpoint also lets it skip the model
session for an unfinished chapter. It skips recorded remote mutations except
when restoring the observed Blocked status to the expected chapter status.
Changed artifacts, branch, base, policy, profile, risk, or candidate head stop
recovery. Retryable session stops can resume automatically. A human gate
still requires a recorded decision. Never delete or edit manifest events
to clear a blocker. A restart reuses the current chapter
attempt and skips mutations recorded for that attempt. Only a fresh
`flow.py retry --apply` dispatch matching the latest trusted retry note advances
an existing unpublished attempt, even if the previous job left no blocker.
If the trusted publisher runs after a session cancellation, it records
a retryable stop without reading the handoff. A cancelled publisher itself
may leave no event. Replaying the same dispatch consumes
no additional attempt. The leaf budget includes the first attempt. Without
durable recovery, separate jobs do not share attempt history.

After resolving the reported cause, a human records that decision explicitly:

```powershell
py .claude/skills/sw-factory/skills/shared/scripts/run_manifest.py resolve `
  --directory artifacts/afk-delivery/<issue-number> `
  --by "Release owner" `
  --reason "Reviewed the blocker and corrected its external dependency"
```

The runner may then be started again. It must not invoke this resolution
command itself, and dry-run or unpublished operations remain planned rather
than being recorded as completed remote mutations.

## From approval to merge without manual steps

After you approve the PRD and the definition (specification with its ADR or
no-ADR assessment) and merge them to `main`, the workflows below run the rest:

```text
approved definition on main
  -> ELIMS planning: product review, issue plan, issue review,
     policy approval of the plan, issue publication, plan PR merged
  -> ELIMS label waves: labels one dependency-ready leaf (ELIMS_MAX_PARALLEL)
  -> ELIMS delivery: Ch.05 -> Ch.06 -> Ch.07 on a branch from the integration branch
  -> ELIMS merge: squash-merges the leaf into the integration branch, closes the leaf
  -> ELIMS label waves: labels the next leaf ... until every leaf is merged
  -> ELIMS feature: merges main into the integration branch, prepares one
     human acceptance, opens the feature pull request to main
  -> you: run the E2E plan, /acceptance-result-recorder, /accept <feature PR>
  -> ELIMS merge: merges the feature to main with a merge commit
```

You act only where the pinned **ELIMS status** issue lists you under
**Needs you**: a planning question, a blocked leaf that the retries cannot
fix, a merge conflict of the integration branch, or the feature acceptance.

### Planning autopilot

`.claude/skills/sw-factory/skills/shared/scripts/afk_planning.py` plans every approved package
whose plan is not published. It works on `chore/no-issue-plan-<prd>` and keeps
the proposed plan there. In warning mode the publisher records policy approval locally. In strict
mode it stops for [owner review](authentication.md#publish-a-plan-with-strict-gates).
The verified issue mapping is separate from the approved document. An interrupted publication
can retry from the proposal. Review a conflicting issue or a branch containing
changes beyond proposed planning documents before restarting.

| Stage | Who | Result |
| --- | --- | --- |
| shape | headless `/delivery-planning-orchestrator` (autopilot mode) | Product review when needed, proposed plan with `product_review: pass` and `issue_review: pass` |
| approve (warning mode only) | the runner: `flow.py approve-plan <plan> --apply` | `approved_by: ELIMS autopilot`, `approval_basis` naming your definition approval, `delivery_mode: feature` |
| publish | trusted runner using the base issue and label helpers | Issues and hierarchy on GitHub without `rdy-to-implement`; mapping recorded beside the plan |
| merge | the runner | Plan pull request merged after CI; the push starts the label waves |

The agents take the recommended option for reversible delivery decisions and
record each one in the plan's **Agent decisions** section. A decision that
changes approved scope or behavior, accepts a new risk, needs a fact outside
the repository, or lowers a profile opens an issue labelled `elims-planning`.
A human listed in `ELIMS_GATE_OWNERS` can answer in an issue comment.
The hourly label-wave run restarts planning after an authorized answer.
Only these answers enter the planning prompt. An acknowledgement from
the configured runner marks earlier answers as consumed for dispatch.
An unrelated comment cannot restart planning or hide a pending answer.

The retry command and status report accept delivery notes from those
owners and the exact `ELIMS_AUTOMATION_LOGIN`. Automation may report a
transient stop or acknowledge a restart. It cannot supply a human answer,
even if its login appears in the owner list. These checks apply in warning
mode too. They use the GitHub comment author's login across all pages,
ignoring case, repository association and names written in the body.
Set both variables in local shells as well as repository settings. An
empty owner list authorizes no human answers.

The planning session receives the model credential and a read-only GitHub
token. It shapes proposed plans and review documents in an isolated worktree.
The publication job reads the handoff from outside its base checkout, rechecks
the plan against the approved definition and invokes the issue helpers directly.
Only the trusted job can commit, push, open or merge the plan pull request.

Use the issue-plan template with the tracking identifier, one draft per child,
parents before children, and explicit planned labels. All stable identifiers
are checked before the first issue write. A conflicting issue stops publication.
The runner checks the returned numbers, titles, URLs, markers and labels, then
writes the publication record. The label-wave workflow owns readiness.
A failed planning session opens or updates the planning issue.

```powershell
uv run python .claude/skills/sw-factory/skills/shared/scripts/afk_planning.py --dry-run
uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py approve-plan <plan> # plan only; --apply is the runner's
```

### Feature mode

The hosted feature jobs independently check completion and the existing pull
requests. The session prepares the acceptance documents when required. Only
the publisher may push the integration branch, open the pull request, attach
labels or comment on the tracking issue. It derives the acceptance decision
from trusted policy and leaf data. A waiver marker cannot override that decision.
The publisher records a failure note if the session or its handoff fails.

A plan's `delivery_mode` is `feature` unless it says `leaf`. In feature mode:

- the integration branch is `integration/<tracking issue>-<slug>`; the
  delivery runner creates it from `main` for the first leaf;
- each leaf branches from the integration branch, runs Chapters 5 to 7, and
  goes to `Ready to merge`; the merge workflow squash-merges it into the
  integration branch after CI and closes the leaf issue;
- when every leaf is completed, `afk_feature.py` merges `main` into the
  integration branch (a conflict stops it with a comment on the tracking
  issue), decides with `feature_acceptance_required` whether you must accept,
  prepares one E2E plan for the whole feature, and opens the feature pull
  request;
- the receipt `ISSUE-<tracking>-acceptance.json` names the tracking issue and
  the feature pull request's head; `/accept <feature PR>` checks it and the
  Chapter 6 and 7 assessments of every leaf, then adds `auto-merge`;
- the merge workflow merges the feature with a merge commit, so Release Please
  sees each leaf's Conventional Commit.

Nothing reaches `main` before your acceptance, so no release happens between
two leaves of one feature.

### Stops and retries

When a chapter stops, the trusted publisher first posts a classified
issue comment, then moves the leaf to `Blocked`. The note includes the
run link when available and a machine-readable delivery marker. A runner
failure outside the session uses `harness-error` and a short description
of the failed operation. For a failure after a successful push, check
the remote branch before retrying. The runner does not undo that push.

A cancelled upstream job keeps the `cancelled` classification even when
it produced no artifact. A missing artifact after a successful session
is a harness failure. The publisher can report an early lookup failure
only when the repository and published leaf can be verified.

If the comment fails, the runner reports that failure in the job log
and still attempts the Project transition. If the Project is unavailable,
the comment remains on the issue. A failed reporting step does not start
a second reporting cycle. Check both destinations after a service outage.
A stopped host or a job killed before the publisher runs cannot guarantee
either write. The next run reads the actual Project status.

The session runner uses the process exit, structured result and API retry
events. A number or phrase in the report or stderr never triggers a retry.
A real client must report the sw-factory plugin at initialization. Plugin
errors and missing or disconnected required MCP servers block success.
Browser chapters require Playwright. Context Mode is required when enabled
for the chapter. The session manifest records the final state and retry count.

| State | Condition | Automatic retry |
| --- | --- | --- |
| `verdict` | One recognized `VERDICT:` line in a successful result, exit zero and no errors | None. Follow the chapter verdict. |
| `transient` | HTTP 429 or 5xx failure, exhausted retry evidence, or structured network failure without a result | Within the budget |
| `max-turns` | The client reports `error_max_turns` | Once within the budget |
| `timeout` | The runner ends the session at its time limit | Once within the budget |
| `cancelled` | SIGINT or SIGTERM interrupts the session | Within the budget |
| `error` | Other failures, including success without a verdict or invalid initialization | None |
| `harness-error` | The runner cannot launch or execute the client | None |

The runner uses a 3600-second limit per session. Set
`ELIMS_SESSION_TIMEOUT_SECONDS` to a positive integer in the runner
environment to change it. The retry scheduler reads authorized delivery
notes, waits for `ELIMS_RETRY_AFTER_MINUTES` (default 60) and enforces the
shared budget. A verified escalation still needs `/accept-limitations`.
The host may terminate a job before it can write a note.

A failed retry comment or dispatch is logged with the issue number. The
scheduler processes the remaining leaves before returning a failure. If a
dispatch response was lost, check the run queue before intervening. The
existing retry marker suppresses duplicate dispatches for six hours.

## Budget control

The Claude plan is fixed, so the workflows spread it over time.

- **One delivery at a time.** The label-wave workflow keeps at most
  `ELIMS_MAX_PARALLEL` (default 1) leaves in delivery and labels the next
  dependency-ready leaf when one finishes. Older plans go first.
- **Plan hold.** To let a newer plan go first, the owner sets
  `delivery_hold: true` in the older plan's front matter and removes
  `rdy-to-implement` from its leaves. The label-wave workflow then skips the
  plan, and its leaves do not count against the limit. Remove the key to
  resume the plan.
- **Plan-limit stops.** A structured rate-limit failure is a
  `transient` stop (see Stops and retries): the hourly label-wave run starts
  the delivery again after `ELIMS_RETRY_AFTER_MINUTES`, within the retry budget.
- **Models.** Skills set their models in their frontmatter (see Models below).
  `ELIMS_AFK_MODEL`, or `ELIMS_AFK_MODEL_CH05` to `ELIMS_AFK_MODEL_CH08` for one
  chapter, sets the model of the chapter's top-level session only;
  `ELIMS_AFK_MODEL_PLANNING` sets the model of the planning sessions. Use them
  after the factory report shows which chapter costs the most.

## Protecting main

`ELIMS main guard` watches CI on `main`. A failure is rerun once. If the rerun
passes, the failure was flaky and becomes a `follow-up` issue
(`.claude/skills/sw-factory/skills/shared/rules/flaky-tests.md`). If it fails again and the commit
came from an automatic merge, the guard opens a revert pull request
(auto-merged when the repository allows it), reopens the leaf, removes
`rdy-to-implement`, and moves it to `Blocked` with an explanation. Any other
failing commit gets a `type:bug` issue.

## Rule audit

After each successful chapter, the runner checks in code
(`autonomy_audit.py`) that the agents kept to the rules: every
`[AGENT-DECISION]` is complete and none decides a risky topic, no follow-up
hides a required finding, and no chapter reports more than five correction
rounds. A violation blocks the chapter for a human. The planted cases in
`.claude/evals/autonomy/cases.json` run in CI.

## Factory report

The runner posts one `elims-metrics` comment per run on the leaf: outcome,
duration, follow-ups, and for each chapter the model, verdict, minutes, turns,
correction rounds, tokens by kind, and cost. Every Monday `ELIMS report`
summarizes the last week in the **ELIMS factory report** issue: outcomes, cost
per accepted leaf, first-pass acceptance, the costliest chapter, blocking
verdicts, follow-ups, and lessons.

## Hardware acceptance

For a hardware leaf, the E2E test author prepares a bench record from
`.claude/skills/sw-factory/skills/shared/templates/hardware-bench-acceptance-template.md`: unit,
calibrated equipment, safety precautions, rail limits, and one row per
scenario. The human fills in every measured value and signs; the result
recorder blocks an incomplete record.

## Autonomous decisions

Agents ask the human only for risky decisions: product scope or success
measures, security and privacy, data integrity and migration, public contracts,
hardware safety, new dependencies or costs, deployment, anything that
contradicts an accepted decision or lowers a gate, and anything costly to
reverse. They decide the rest with the recommended choice (repository precedent
first, then a workflow lesson, then the smallest reversible option) and record
it as `[AGENT-DECISION]`
(`.claude/skills/sw-factory/skills/shared/rules/autonomous-decisions.md`). This applies to the
PRD, the specification, the ADR or no-ADR assessment, the issue plan, and
implementation. The consolidated definition approval lists every agent
decision; an override is recorded and teaches the workflow.

Each phase runs at most five correction rounds without a human. From the second
round, a remaining finding that is not a failure of approved behavior or a
safety-floor gap becomes a follow-up.

## Learning

Reviewers record the pattern of each required finding, and the product
workflow records each human override, as observations in
`.claude/learning/observations/`. Every Monday, `ELIMS learn` proposes the
patterns seen for three issues or PRDs, or overridden twice, as lessons in one
pull request. Merging it adopts them in `.claude/learning/lessons.md`, which
every agent reads. See `.claude/learning/README.md`. Learning runs no Claude
session.

## Good enough: follow-up issues

A chapter passes when the approved behavior works and the safety floor holds.
Reviewers classify each finding as required, follow-up, or optional
(`.claude/skills/sw-factory/skills/shared/rules/review-convergence.md`). Only required findings
start a correction cycle. On a second correction pass, a remaining finding that
is not a failure of approved behavior or a safety-floor gap becomes a follow-up.

Reviewers report follow-ups in `elims-follow-up` blocks. After the run, the
runner reads the blocks in the chapter session logs and opens one GitHub issue
per new follow-up, labelled `follow-up`, its type, and its areas, and lists them
in a comment on the leaf. A marker in each issue body prevents duplicates when a
run resumes. Follow-up issues have no `rdy-to-implement`; triage them like any
other idea.

In an interactive run, preview and open the follow-ups of a review report:

```powershell
uv run python .claude/skills/sw-factory/skills/shared/scripts/follow_ups.py --from <report> --repo FabienMeyer/elims --source <issue>
uv run python .claude/skills/sw-factory/skills/shared/scripts/follow_ups.py --from <report> --repo FabienMeyer/elims --source <issue> --apply
```

## Workflows

| Workflow | Trigger | Effect |
| --- | --- | --- |
| `ELIMS planning` | An approved PRD, specification, ADR, or assessment reaches `main`; manual run with a PRD | Separates plan shaping from trusted approval and issue publication. |
| `ELIMS delivery` | `rdy-to-implement` added by a maintainer, manual run, or a transient-stop retry | Pairs `afk_delivery.py --role session` with `--role publish` for each chapter. |
| `ELIMS label waves` | An issue closes as completed, a published plan reaches `main`, hourly, or manual run | Labels dependency-ready leaves up to `ELIMS_MAX_PARALLEL` (default 1), restarts transient stops (`flow.py retry`), and restarts answered planning questions. |
| `ELIMS merge` | `auto-merge` added to a ready leaf or feature pull request | Leaf: checks `Ready to merge`, waits for CI, squash-merges, and closes the leaf when the base is an integration branch. Feature: checks that every leaf is completed, waits for CI, and merges with a merge commit. |
| `ELIMS feature` | A leaf closes as completed, or manual run | Pairs acceptance preparation with trusted publication after all leaves complete. |
| `ELIMS main guard` | CI completes on `main` | Reruns a failure once; reverts a failing automatic merge or records a flaky job. |
| `ELIMS report` | Every Monday, or manual run | Writes the weekly **ELIMS factory report** issue from the run metrics. |
| `KiCad design review` | A pull request changes KiCad files | Runs kicad-happy, comments the report, keeps the JSON, and fails on a critical finding. |
| `ELIMS learn` | Every Monday, or manual run | Proposes repeated review patterns and overrides as workflow lessons in a pull request. |
| `ELIMS status` | Issue, pull-request, and workflow events; pushes to `main`; daily | Updates the pinned **ELIMS status** issue: what needs you, what agents are doing, next tasks, and the leaf board. |

Each workflow, and the Dependabot auto-merge workflow, first calls the
reusable `ELIMS config` workflow. It reads `repository`, `project.owner`, and
`project.number` from `.github/elims-project.yml` with `flow.py config`, and the
workflow continues only in the repository that the file names. A fork or a copy
of this repository does nothing until its own file names it. The scripts read
the same file, so it is the only place that names the repository and Project.

Follow the [automation identity setup](authentication.md#trusted-publication)
for all nine publication workflows, including learn, main guard, status
and report. Model access is configured separately.

- `CLAUDE_CODE_OAUTH_TOKEN`: created with `claude setup-token`. `ELIMS planning`,
  `ELIMS delivery`, and `ELIMS feature` use it. Their runs use the owner's Claude
  plan and share its usage limits with interactive sessions, which is why one
  leaf runs at a time by default and a usage-limit stop is retried later.

Optional repository variables: `ELIMS_MAX_PARALLEL` (leaves in delivery at the
same time, default 1), `ELIMS_RETRY_AFTER_MINUTES` (wait before a transient
retry, default 60), `ELIMS_AFK_PERMISSION_MODE`, and the
model variables in Budget control.

Set each secret with `gh secret set <name> --repo <owner>/<repository>`, which
prompts for the value and keeps it out of the shell history.

## Human gates

Read the [authenticated gate procedure](authentication.md#factory-approval-and-acceptance)
before changing gate settings. Warning mode preserves current decisions.
Strict mode requires a GitHub owner action on the exact content. The planning
runner cannot supply that action. New plans then need owner review instead of
the default automated policy approval. The status report identifies missing
or stale proof. Use `flow.py gate-record <path>` to inspect an approval.
The owner decides when to enable enforcement after Wave A validation.

| Gate | Command | Replaces |
| --- | --- | --- |
| PRD approval | `/approve <PRD>` | — |
| Definition approval | `/approve <specification> <ADR or assessment>`, then merge to `main` | Separate specification, architecture, and issue-plan approvals, and the manual publication |
| Feature acceptance (unless the policy permits the waiver) | `/acceptance-result-recorder`, then `/accept <feature pull request>` | One acceptance per leaf and the manual merge |

`/next` prints the pending gate or the exact next command with resolved paths.
`/status` shows the full report of `.claude/skills/sw-factory/skills/shared/scripts/status.py`, the
same report as the pinned **ELIMS status** issue. Mark an open question in a
draft or proposed artifact with a trailing `?`, `[OPEN]`, or `TBD` so that the
report lists it.

## Models

Each skill sets its model in its `SKILL.md` frontmatter, so a run spends the
plan's usage where it matters most:

| Model | Skills |
| --- | --- |
| `haiku` | Chapter 5 to 8 orchestrators, issue publisher, acceptance result recorder: routing, scripts, and verdicts. |
| `sonnet` | Shapers (idea, specification, issue), TDD, implementation, refactor, system validation, documentation writer and reviewers, E2E test author. |
| `opus` | Architecture shaper, product and issue reviewers, code reviewer, diagnostic engineer, technical verifier: the independent checks that stop costly correction loops. |

If an orchestrator on `haiku` misroutes a correction, set it back to `sonnet`.

A skill's `model` and `effort` apply only when the skill starts the turn with
`/name` or runs as a forked subagent (`context: fork`). A skill that another
skill invokes inline keeps the session model. For this reason, every reviewer,
verifier, and engineer runs forked, and each chapter session runs on the model
of its orchestrator.

Each skill keeps the default effort (`medium`) unless its frontmatter sets
another level:

| Effort | Skills |
| --- | --- |
| `high` | Architecture shaper, product and issue reviewers, code reviewer, diagnostic engineer, technical, security, and electronics verifiers. |
| `low` | Chapter 7 and 8 orchestrators, issue publisher, acceptance result recorder. |

The `CLAUDE_CODE_EFFORT_LEVEL` environment variable overrides every skill
level, so do not set it in the runner workflows.

## Token use

Most tokens of a chapter are context that each turn reads again. These rules
keep that context small:

- The runner starts every session with `--strict-mcp-config`. Only Chapter 6
  and Chapter 8 sessions load the project MCP servers (`.mcp.json`, Playwright),
  because only their skills drive the local app.
- Skills that run commands follow
  `.claude/skills/sw-factory/skills/shared/rules/quiet-commands.md`: checks run
  through `run_check.py`, which keeps the full log as evidence and returns the
  exit code, test counts, and failure lines.
- Independent reviewers start from the packet of `review_context.py`: approved
  paths, the anchor, and the changed files, without the implementer's reasoning.
- Every forked skill follows
  `.claude/skills/sw-factory/skills/shared/rules/compact-handoff.md`: its final
  response gives the verdict and the actionable findings in full, one line per
  passed check, and paths instead of copied content.
- Artifacts no longer carry a hand-written `context-report` block. The run
  metrics below measure the real usage.

Each `elims-metrics` comment records the token kinds, API-equivalent cost,
effort, models, AI calls, attempts, and correction rounds of each chapter. See
[Factory optimization](factory-optimization.md) for the fields, the check
runner, delegation, and the benchmark. Use these values, not the requested
chapter model, to decide a model or effort change.

## Post-session write checks

The trusted publisher checks the candidate before committing observations
or advancing the chapter. It reads the leaf's Parallel ownership row from
the trusted plan, preserving case and directory boundaries. Missing or
ambiguous rows grant no ownership. The implementer can also write tests.
Chapters 5 and 6 share the current plan-local leaf matrix. Chapter 6 writes
its verification receipt and, when the evidence contract requires security
review, the security receipt named with the GitHub issue number.
The documentation writer can change docs and README.md files, plus Markdown
pages in the docs directories of explicitly owned backend, frontend and
package components. Root mkdocs.yml and CHANGELOG.md remain out of scope.
Chapter 7 cannot rewrite approved or accepted artifacts, decision assessments
or change packages. Its only writable traceability file is its assigned
Chapter 7 receipt. A newly derived risk factor still requires fresh Chapter 6 evidence. In leaf mode, Chapter 8 may write only
`docs/product/traceability/ISSUE-<number>-e2e-plan.md` for the current GitHub
issue. The plan grants no acceptance and cannot replace the human receipt.
An analyst is limited to product, specification and decision
documents. Security and system validation use their assigned receipt,
and electronics may also write under hardware.

The protected roots and filenames live in workflow_policy.py. They cover
`.claude/`, `.github/`, `.githooks/`, `scripts/`, `tools/` and `.gitlab/`, as
well as named files such as `.mcp.json`, `CLAUDE.md` and `conftest.py`.
The [handoff](#delivery-jobs-and-handoff) still rejects `.github/` changes
even when the plan grants infrastructure access. A change
limited to the root pyproject.toml project table still needs ordinary
write access. Changes to coverage settings require the protected grant.

Only an explicit infrastructure factor in the matching plan section and
an authenticated owner approval of that revision lift the protected-path
restriction. A derived factor, an edited issue or warning mode grants
nothing. Ownership and the separate handoff restrictions still apply.
The factor retains human acceptance, at the feature gate in feature mode.
A blocked verdict names the rejected files. Correct the scope or obtain
approval for a revised plan before starting a fresh run.

For an independent review, start with a clean isolated checkout. Save its
commit outside the session and run the trusted review_anchor.py with
`--base <base> --review-start <saved-commit>` at the end. Reject the
review on failure. The comparison includes traceability files normally
excluded from content anchors. A chapter diff alone cannot attribute an
edit to a nested reviewer sharing the writer's worktree.

The session-scope manifest event records the reference commit, changed
path count, denied paths, profile and elapsed seconds from the start of
Git comparison through the policy decision. Both sides of a rename count.
The check includes committed, staged, working-tree and non-ignored new
files. It blocks above 120 seconds. This interval excludes model time,
artifact transfer and publication. Measure it again on the hosted runner
before enabling unattended delivery.

## Risk from candidate paths

The effective factors are the union of the plan, issue and changed paths.
The strictest declared or recommended profile wins. The risk label remains
an independent acceptance constraint. Derivation never grants permission
to edit a protected file.

| Repository-relative change | Added factor | Minimum profile |
| --- | --- | --- |
| `backend/alembic/**` or `backend/app/alembic/**` | migration | critical |
| `.claude/**`, `.github/**` or a checker configuration | infrastructure | critical |
| `frontend/**` | user-interface | significant |
| Authentication, authorization or security modules in backend or frontend | security | critical |

See SECURITY_MODULES and CHECKER_CONFIGS in workflow_policy.py for the
exact names. Matching uses whole module names. A frontend authentication
change adds both factors. Path classification conservatively counts all
pyproject.toml edits, including metadata, when choosing evidence. The
protected-write rule separately distinguishes project-only edits.

Pass each path to assess_change.py with a repeated `--changed-path`.
Include deleted paths and both rename endpoints. The trusted runner
recomputes the policy from Git, records the Chapter 5 decision in the
manifest and checks the effective profile against subsequent evidence.
If documentation introduces a new factor, move the change into the
implementation and rerun verification. A migration keeps human acceptance
even on a trivial low-risk leaf. In feature mode the runner also checks
the full integration diff before deciding on feature acceptance.

## Factory rollback drill

Pause new deliveries and record the current commit, flag values and active
leaf heads. Keep credentials and Project settings separate from Git history.
**A revert does not undo PAT retirement.** Keep retired tokens revoked.
If the replacement identity fails verification, stop publication and repair
that identity before resuming.

### Flag rollback (AC-28)

Change one setting at a time in an isolated environment. Record the default
report from the following command, then repeat it with each variable set to
zero and compare the reports.

```bash
checks=.claude/skills/sw-factory/skills/shared
uv run --no-sync python "$checks/scripts/workflow_evals.py"
ELIMS_AUTHENTICATED_GATES=0 uv run --no-sync python "$checks/scripts/workflow_evals.py"
ELIMS_DURABLE_RESUME=0 uv run --no-sync python "$checks/scripts/workflow_evals.py"
uv run --no-sync pytest "$checks/tests/test_rollback.py"
```

- With authenticated gates off, an approved artifact without authenticated
  proof produces a warning. A draft still fails. This reduces assurance.
  Review any intervening approvals before restoring strict enforcement.
- With durable resume off, the runner reads local history and checks the
  candidate head. It neither reads nor updates stored run refs. Reconcile
  any branch movement before enabling cross-job recovery again.

### Unflagged package rollback (AC-29)

Start a disposable integration branch at the squash commit under test. On
a second local branch revert that commit with `git revert --no-edit`.
Merge the revert branch once with `git merge --no-ff` into the disposable
branch. Compare the resulting tree with the squash commit's parent using
`git diff --exit-code`. Run the full plugin tests and compare the affected
command's output with its saved pre-change output. Stop on any mismatch.
For a live rollback review later dependencies and use a separate reviewed PR.

The offline drill used the unflagged catalogue package from PR #201
(`61ccc7dcfe69`). The local test copy restored the pre-catalogue tree
and the original five policy results in one merge. The PR for issue #165
records the suite results and scope of the local copy.

## Claude Code compatibility and rollback

The shared policy lives in
`.claude/skills/sw-factory/skills/shared/scripts/claude_runtime.json`.
The provisional local minimum is 2.1.324. There is no upper limit for
stable local releases. The initial candidate is 2.1.355. Neither release
has been qualified on this project yet. A null reference blocks autonomous
installation before npm runs. Keep workflows disabled during bootstrap.

Run these commands from the repository root. The check inspects the
installed client's version and required CLI options without a model call.

```sh
runtime=.claude/skills/sw-factory/skills/shared/scripts/claude_runtime.py
python3 -I "$runtime" check
```

On a qualification machine, install the intended stable candidate and
verify its hooks, permission behavior, skill invocation, streaming output
and model attribution on a controlled test leaf. After these checks pass,
run `python3 -I "$runtime" promote`. This repeats the CLI probe and writes
the installed version as the exact reference, retaining the old reference
for rollback. The command does not perform live qualification or publish
changes. Review and commit the policy with the evidence. There is no
scheduled release lookup. The next autonomous jobs automatically use the
committed reference. The legacy version variable is no longer read.

The install step tries the previous reference if installation or the CLI
probe fails. Both versions must satisfy the minimum. A session checks the
selected version again and disables automatic self-updates. No model call
is retried by this mechanism. To revert the policy explicitly, run
`python3 -I "$runtime" rollback` and commit the updated policy. Only one
previous version is retained. Before the first promotion there is no
fallback. Never lower the minimum as part of automatic recovery.

### Session evidence

Each invocation gets a separate session manifest under
`sessions/<id>/events.jsonl` in the run logs. The first event records the
client version, requested model, skill model, observed model IDs, effort,
plugin tree digest, policy version, permission mode, turn limit, prompt
digest and external tool settings. It is finalized after collecting the
client stream. An empty observed list means no model was reported.
A different invocation never reuses the prior session record. Delivery
checkpoint recovery remains separate and retains its existing checks.

Dry runs log a preview marked `dry-run`. Simulated clients use
`simulated`. Successful split jobs include the event at the start of
`session.jsonl`. A failed job still exports only its safe stop marker.
Session evidence does not authorize a gate or establish that a skill
overrode a requested model.

### Runner observation files

The runner records learning observations after scope, evidence and chapter
checks. Session writes under `.claude/learning/observations/` are denied even
for approved infrastructure work. Chapter 7 compares the documentation
receipt with the session diff before recording observations.

For policy and implementation file lists, only a newly added regular
`.claude/learning/observations/ISSUE-<number>.jsonl` for an in-scope leaf
can be omitted. The file must contain unique canonical learning records
with phases and fit within 256 KiB. Existing files, renames, unexpected paths
and invalid data remain subject to normal policy. The merge check verifies
the candidate tree mode and blob identity at the exact head. This structural
check does not authenticate the author of a manually added file.

### Handoff and runtime diagnostics

A rejected blob reports its checked repository path, limited to 240 characters.
The scanner preserves invalid bytes during secret detection. Files with NUL
bytes or invalid UTF-8 require owner review except for the PNG subset below.
A binary rejection does not establish that a file contains a secret.

Both jobs accept non-executable `.png` files with a valid PNG signature and
exactly one IHDR, IDAT and IEND chunk in that order. Each chunk must have a
valid CRC. Use 8-bit grayscale or RGB with optional alpha, no interlacing,
no metadata and filter type zero on every row. Each dimension is limited to
16,384 pixels. The total decoded row budget per snapshot is 32 MiB, including
filter bytes. The scanner checks the original bytes, decompressed rows and
contiguous pixels against the same credential rules. Other formats, invalid
checksums, excess data and unsupported encodings stop the handoff. The
transport does not convert assets or change the session write scope.

For AC-34, the runtime probe records the digest of the matched tool-use ID
and only recognized response wording. It masks free-form suffixes. A denied
rate limit, a mismatched ID, or an ambiguous result is inconclusive. Simulated
receipts cannot qualify a live client.

### Offline isolation checks and hosted qualification

Before probing the client, the session runner refuses a nonempty
`ELIMS_APP_PRIVATE_KEY`, `ELIMS_BOT_TOKEN` or `ELIMS_AUTOMATION_TOKEN`.
The read-only job token and model credential are separate inputs. This guard
does not grant access or verify the scopes of a token.

The Linux subprocess fixture in `test_delivery_jobs.py` runs the session
launcher against a temporary stub. A clean case must pass. Four independent
negative controls insert a synthetic marker in the child environment, a
temporary Git configuration, a simulated process environment or a workspace
file. The stub emits a verdict only. It never reads host process environments
or sends a request to GitHub or a model.

HV-02 remains open. During hosted qualification, verify the actual job boundary
and the read-only token restrictions in a disposable test repository. Record
the candidate SHA, run ID, job permissions, observed results and independent
review. Never attach environment dumps, credentials or raw process data.
Keep hosted evidence separate from the simulated checks.
