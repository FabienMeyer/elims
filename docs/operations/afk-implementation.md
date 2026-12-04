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
`.claude/skills/shared/hooks/guard_gated_mutations.py` examines the command.
The hook applies to the main session and to every subagent that a skill
starts.

The hook gives one of three results:

| Result | Effect | Commands |
| --- | --- | --- |
| Deny | Claude Code does not run the command. | `gh pr merge` and merge requests through `gh api`; adding, removing, or deleting the `rdy-to-implement` or `auto-merge` label directly; `git push` with `--force`, `--force-with-lease`, `--delete`, `--mirror`, or a `+` or `:` refspec; `git push` to `main` or `master`; `git push` without a refspec from `main`, `master`, or an unknown branch; `gh issue delete` and `gh issue transfer`; `gh repo delete`, `archive`, and `rename`; `gh release delete`; `gh secret` and `gh variable` changes; `gh auth token`. |
| Ask | Claude Code shows a permission prompt. A person must approve the command. | `git push` of a work branch; `gh pr`, `gh issue`, `gh label`, `gh release`, `gh project`, `gh repo`, `gh workflow`, `gh run`, and `gh ruleset` subcommands that change GitHub state; `gh api` requests that use a method other than `GET` or a GraphQL mutation; a Python script started with `--apply` or `--publish`. |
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

The tests in `.claude/skills/shared/tests/test_guard_gated_mutations.py`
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

`.claude/skills/shared/scripts/afk_delivery.py` takes one labelled leaf from
Chapter 5 to the human gate. It resolves the approved plan, PRD,
specification, architecture result, risk, and branch from the issue number,
then starts each chapter orchestrator in its own headless Claude Code session:

```text
Ch.05 implementation -> Ch.06 verification and validation -> Ch.07 documentation
  eligible low-risk trivial/standard change -> Ready to merge -> CI -> merge
  acceptance-required change -> Ch.08 preparation -> ready-for-human-acceptance
```

The runner continues only when a chapter returns its success verdict. On any
other verdict it stops and moves the issue to `Blocked`.

```powershell
uv run python .claude/skills/shared/scripts/afk_delivery.py --issue 42 --dry-run
uv run python .claude/skills/shared/scripts/afk_delivery.py --issue 42 --publish
```

| Option | Purpose |
| --- | --- |
| `--publish` | The runner commits, pushes, opens the draft pull request, marks it ready, and moves Project status between chapters. Without it, work stays local and the runner prints the planned operations. |
| `--dry-run` | Print every step. Run neither Claude Code nor Git. |
| `--in-place` | Use the current checkout instead of a worktree (CI). |
| `--max-turns` | Maximum Claude Code turns for each chapter (default `200`). |
| `--permission-mode` | Claude Code permission mode (default `auto`, or `ELIMS_AFK_PERMISSION_MODE`). |

Agents inside the run never push, open pull requests, or change Project status.
The gate hook refuses those commands because no human answers a prompt. The
runner applies them itself; `--publish` and the `rdy-to-implement` label are the
human authorization. Logs and chapter reports are in `artifacts/afk-delivery/<issue>/`.

Chapter 6 also writes `ISSUE-<number>-ch06.json` and
`ISSUE-<number>-ch06-assessment.json` under `docs/product/traceability/`. The
assessment checks the approved profile, current policy, verifier independence,
candidate tree, required evidence, commands, artifacts, exceptions, and
limitations. Only `high/pass` continues unattended. `medium/escalate` stops for
an explicit human decision, while `low/block` stops for correction. A numeric
confidence percentage is deliberately not used because the evidence categories
are gates, not interchangeable weighted signals.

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
Chapter 6 or Chapter 7 assessments. A low-risk label waives this gate only for
trivial or standard changes whose approved factors do not independently require
human acceptance. CI and the merge workflow still recheck the exact PR head.

### Recovery manifest

Each delivery writes append-only events to
`artifacts/afk-delivery/<issue>/events.jsonl` and derives
`run-manifest.json` from them. The identity binds the issue, branch, base,
policy version, workflow profile, risk, and approved artifact hashes. Chapter
checkpoints additionally bind the candidate head and report.

On restart, the runner skips only completed chapters whose identity and head
still match. It also skips remote mutations with completed idempotency keys.
Changed artifacts, branch, base, policy, profile, risk, or candidate head stop
recovery. A blocked run requires a recorded human resolution; do not delete or
edit manifest events to make it resumable. Each leaf's retry budget limits
interrupted attempts before the runner blocks further execution.

After resolving the reported cause, a human records that decision explicitly:

```powershell
py .claude/skills/shared/scripts/run_manifest.py resolve `
  --directory artifacts/afk-delivery/<issue-number> `
  --by "Release owner" `
  --reason "Reviewed the blocker and corrected its external dependency"
```

The runner may then be started again. It must not invoke this resolution
command itself, and dry-run or unpublished operations remain planned rather
than being recorded as completed remote mutations.

## Workflows

| Workflow | Trigger | Effect |
| --- | --- | --- |
| `ELIMS delivery` | `rdy-to-implement` added by a maintainer, or manual run | Runs `afk_delivery.py --publish` for the leaf. |
| `ELIMS label waves` | An issue closes as completed, or manual run | Adds `rdy-to-implement` to every open leaf of an approved, published plan whose dependencies are all completed. |
| `ELIMS status` | Issue, pull-request, and workflow events; pushes to `main`; daily | Updates the pinned **ELIMS status** issue: what needs you, what agents are doing, next tasks, and the leaf board. |
| `ELIMS merge` | `auto-merge` added to a ready leaf pull request | Checks that the issue is `Ready to merge`, waits for CI on the head commit, and squash-merges. |

Each workflow, and the Dependabot auto-merge workflow, first calls the
reusable `ELIMS config` workflow. It reads `repository`, `project.owner`, and
`project.number` from `.github/elims-project.yml` with `flow.py config`, and the
workflow continues only in the repository that the file names. A fork or a copy
of this repository does nothing until its own file names it. The scripts read
the same file, so it is the only place that names the repository and Project.

The workflows need two repository secrets:

- `ELIMS_AUTOMATION_TOKEN`: a maintainer's personal access token (classic)
  with the `repo` and `project` scopes. The workflows read and update the
  Project, and a fine-grained token cannot access a Project that a user
  account owns. Add the `workflow` scope only if delivery runs must push
  changes under `.github/workflows/`. The `repo` scope reaches every
  repository of the maintainer, so give the token an expiration and renew the
  secret before it expires. Events made with this token start the next
  workflow; events made with the default workflow token do not.
- `CLAUDE_CODE_OAUTH_TOKEN`: created with `claude setup-token`. Only
  `ELIMS delivery` uses it. Its runs use the owner's Claude plan and share its
  usage limits with interactive sessions.

Set each secret with `gh secret set <name> --repo <owner>/<repository>`, which
prompts for the value and keeps it out of the shell history.

## Human gates

| Gate | Command | Replaces |
| --- | --- | --- |
| PRD approval | `/approve <PRD>` | — |
| Definition approval | `/approve <specification> <ADR or assessment>` | Separate specification and architecture approvals |
| Issue-plan approval | `/approve <issue plan>`, then `/github-issue-publisher` | One approval for each label wave |
| Human acceptance (unless policy explicitly permits a low-risk waiver) | `/acceptance-result-recorder`, then `/accept <pull request>` | Separate acceptance and manual merge |

`/next` prints the pending gate or the exact next command with resolved paths.
`/status` shows the full report of `.claude/skills/shared/scripts/status.py`, the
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
