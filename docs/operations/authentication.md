# Authentication

Authentication and authorization behavior must be specified before protected workflows are implemented. Specifications must identify actors, permissions, session behavior, audit requirements, sensitive data, and failure handling.

Production business routes return HTTP 503 until an approved identity and authorization implementation replaces `require_application_access`. Health and readiness probes remain available.

## Factory approval and acceptance

The factory checks the GitHub action and the revision it covers. A name, a date
or an approval status in a file cannot establish who acted. This rule concerns
factory gates only. It does not authorize access to application routes.

A GitHub comment, review or label event attributed to an application through
`performed_via_github_app` cannot establish a human decision, even when the
displayed login is a gate owner. A dedicated automation account can still
acknowledge a planning answer. See the [limitations procedure](afk-implementation.md#accept-limitations)
for the approval of a verification exception.

### Configuration and rollout

The owner controls these values in the trusted runner environment. A workflow
must explicitly pass its configuration to the process.

| Setting | Meaning |
| --- | --- |
| `ELIMS_AUTHENTICATED_GATES` | Default unset (warning mode). Only `1` enforces the checks. Any other value keeps the previous decision and warns when evidence is missing. |
| `ELIMS_GATE_OWNERS` | Default empty. Comma- or whitespace-separated GitHub logins, matched without regard to case. An empty list authorizes nobody. |
| `ELIMS_DURABLE_RESUME` | Default unset (local history only). Only `1` enables [cross-job recovery](afk-implementation.md#durable-split-job-recovery-opt-in) for split delivery jobs. |
| `ELIMS_AUTOMATION_LOGIN` | Dedicated automation login to exclude even if it appears in the owner list. Keep bot and service accounts out of that list. |
| `GITHUB_REPOSITORY` | Trusted GitHub repository in `owner/name` form. Local checks can use `GH_REPO` when this value is absent. |

The planning, delivery, feature, label-wave, merge and status workflows
forward the gate mode, gate owners and automation login from repository
variables. An unset mode still selects warning mode. Delivery also passes
the durable recovery variable. Before claiming enforcement,
review the trusted workflow mapping and test that missing or stale approval
blocks the exact candidate. Follow the
[owner checklist](workflow-reference.md#owner-rollout-checklist).

Keep enforcement off until the owner completes Wave A validation. The read-only
checks use the GitHub CLI against github.com. The account needs read access to
contents, pull requests, reviews and issue events. Missing credentials, failed
queries and unbound evidence cannot authorize a strict gate. Never write a token
to a document or receipt.

### Approve a document

1. Have a separate account open the approval PR. GitHub does not allow PR
   authors to approve their own PR. On that branch, run
   `/approve <paths> --gate-pr 42 --by <owner-login>` with the real number.
   The command writes the locator and approval fields. It does not approve
   the PR. Commit the final files before requesting review.
2. Have a listed owner approve that exact head. The check looks up the current
   head, the review state, the list of files changed in that PR and the file
   contents at that head. A dismissed review or a later request for changes
   from the same reviewer invalidates that review.
3. From the repository root, inspect the record for the document.

```sh
python .claude/skills/sw-factory/skills/shared/scripts/flow.py gate-record docs/product/requirements/approved/PRD-099-example.md
```

Replace the example path with the actual file. The command emits JSON with the
actor, action, PR number, commit and SHA-256 of the exact bytes. It fails if
there is no proof, including in warning mode. Save the output with the run
evidence. A saved record is an audit aid. Every live check reads GitHub again.
A new head needs fresh approval. Line-ending changes also change the digest.

### Publish a plan with strict gates

1. After the independent reviews pass, the planning runner stops at the
   proposed plan and requests owner review. It cannot grant policy approval.
2. Use a separate approval PR based on main that includes the reviewed
   proposal and required product review. Apply the document procedure above
   to the proposed plan. Keep the approval PR head fixed. Merge the approved
   files into main without changing their bytes. Retire the old planning
   branch after preserving the work so a fresh run starts from main.
3. Verify the PRD, specification, architecture result and plan with
   `flow.py gate-record` before resuming planning for the PRD. Revisions
   beyond a historical baseline need new proof. Never update the historical
   digest to bypass review.
4. The trusted publisher writes a sibling `<plan-stem>.publication.json`
   containing the repository, plan ID, SHA-256 of the approved file and
   verified issue numbers. It leaves the approved plan unchanged, including
   its original pending field. Review the mapping on its own publication
   PR. A missing approval, stale digest or invalid mapping blocks strict
   delivery. The wave runner checks the issue markers before labeling.
   Existing published plans with inline tables remain readable.

### Accept a candidate

The existing human receipt must still cover every required scenario, the issue
and the full candidate commit. The acceptance command supplies the target PR.
Standalone receipt checks use `gate_pr` in the receipt. When both are present
they must agree. The PR branch must identify the same leaf or tracking issue.
A different head or a missing approval blocks strict acceptance.

The alternative label is `elims-approved` for a document and `elims-accepted`
for acceptance. It must still be present and its latest application must be by
a listed human. The label event must identify the current commit. If GitHub
omits the commit ID, the check accepts only an event strictly after the PR
merged, when the head was already fixed. For an open PR with an unbound label,
use a review on the exact head. A bot action never counts as an owner review.

### Existing approvals and recovery

The migration preserves eight previously approved documents from commit
`0f6a4a674ff810ce64723924f9cf928903cefa46`. The path and SHA-256 must both
match. A renamed or edited document needs current evidence. A claimed old
approval date cannot extend the exception. The offline status command makes no
GitHub request and reports missing live evidence.

In strict mode the automated policy approver cannot issue a new human approval.
Route the proposed plan through owner review. To roll back enforcement, unset
`ELIMS_AUTHENTICATED_GATES` in the trusted environment. Keep the evidence and
investigate the warning before reenabling it.

## Trusted publication

Keep Actions disabled during setup. Delivery, planning, feature, label waves,
merge, learn, main guard, status and report require an explicit identity.
Before publication, the trusted job
checks the authenticated viewer and update access to the configured user
Project. Missing configuration or denied access stops the job. Delivery
checkpoints bind the verified login and mode to the run. Start a fresh run
after changing identity.

Delivery, planning and feature also run the identity and Project query in
the trusted authorization job before scheduling a model session. Its App
token requests only repository contents read access. The dedicated bot
alternative retains its configured scopes. Neither token is passed to the
session. Publication repeats the check with its own credential.

### Configure the publication environment

Complete these steps before enabling Actions. A workflow reference can
create an empty environment automatically. It does not configure branch
restrictions or move any secrets.

1. In **Settings → Environments**, create `factory-production`. Under
   **Deployment branches and tags**, choose **Selected branches and tags**.
   Add only the branch `main` and no tags. Leave required reviewers and wait
   timers unset. If branch restrictions are unavailable, keep publication
   disabled until the repository supports them.
2. Protect `main` and review changes to workflow files and trusted runner
   code. Any workflow allowed on that branch can request the environment.
   The environment alone does not enforce a workflow allowlist.
3. Store only the selected publication credential (`ELIMS_APP_PRIVATE_KEY`
   or `ELIMS_BOT_TOKEN`) as an environment secret. Remove repository copies
   and exclude this repository from organization secrets of the same names.
   Otherwise a job outside the environment could still read a copy. Keep
   the model credential separate. Model jobs do not use this environment.
4. Keep nonsecret mode, login, owner and App ID variables at repository
   scope so trigger checks can read them before job admission.

### Select the service identity

1. Set `ELIMS_AUTOMATION_LOGIN` to the exact service login. Exclude the repository
   owner, Project owner and gate owners from automation.
2. Prefer `ELIMS_AUTOMATION_MODE=app`. Set variable `ELIMS_APP_ID` and secret
   `ELIMS_APP_PRIVATE_KEY`. Use the App slug followed by `[bot]` as the login.
   Install only on the target repository. Grant the permissions requested by
   the pinned token steps. Omit Workflows permission. Restrict the private
   key to trusted jobs and keep it out of model input and artifacts.
3. If the App cannot update the user Project, record the denial without
   credentials. The owner may explicitly switch to `ELIMS_AUTOMATION_MODE=bot`
   with a dedicated account login and an expiring classic `ELIMS_BOT_TOKEN`
   with exactly `repo` and `project` scopes. Limit account membership because
   those scopes span its accessible resources. Grant repository write and
   Project edit access. There is no automatic credential fallback.

A service label or claim cannot establish human acceptance. For delivery
and merge labels, a User sender must have write, maintain or admin permission.
In App mode a Bot sender must exactly match the configured installation login,
including the `[bot]` suffix. The job must also verify the App identity and
Project access before proceeding. Dispatches use the same sender checks.
A dedicated bot account with a User identity still needs write access.
Confirm actual event types and installation permissions on the hosted runner.
Check the handoff on a test leaf before relying on unattended delivery.
Keep the human merge check and verify owner approval on a service-authored
pull request against the exact revision. Record the run, login, mode and
revision, never HTTP headers or credentials.

Learn and main guard use the GitHub CLI credential helper for pushes.
Checkout never persists a publication token. Main guard uses the built-in
job token to inspect CI and retry failed jobs once. Its issue and revert
steps use the verified service identity. Manual runs of these four
maintenance workflows must target `main`.

| Workflow | App repository permissions |
| --- | --- |
| Learn | Contents and pull requests write |
| Main guard | Contents, issues and pull requests write, Actions read |
| Status | Contents, pull requests and Actions read, issues write |
| Report | Contents read, issues write |

No workflow in this revision reads `ELIMS_AUTOMATION_TOKEN`. Before the
owner retires the old token, verify the deployed revision and test a
lesson PR, a status issue update, a report update and the main guard's
retry, follow-up and revert paths in a test repository. Confirm the actor
on each write and verify that denied Project access stops publication.
Record the run IDs and outcomes without credentials.
For rollback, keep Actions disabled, revert the identity
change and review the restored credential paths before any restart. A code
revert never authorizes restoring a retired PAT. See the
[rollback drill](afk-implementation.md#factory-rollback-drill).

### Verify workflow provenance (HV-05)

Merge and status use `pull_request_target` for same-repository PR events.
The 15 jobs that use publication credentials require both
`refs/heads/main` and their own workflow path at that ref. A different
workflow ref blocks the job. CI still uses `pull_request` and checks the
candidate separately. Under SPEC-003 AC-3 the merge runner checks out
the event base SHA for a main target and trusted main for an integration
target. The integration SHA is input data only. Never run PR head code
or consume candidate artifacts in the privileged PR jobs.

During hosted qualification, use a test repository and synthetic secrets.

1. Confirm an off-main dispatch, a tag and a PR from a fork cannot start
   privileged PR work. Verify an off-main environment deployment is denied
   even when the test workflow omits its own ref check.
2. Change a harmless marker in a candidate workflow. For both main and
   integration targets, verify the trusted definition runs, the PR marker
   is absent, and the checkout matches AC-3. Record the event, workflow
   ref, checkout SHA, candidate SHA and deployment result. If GitHub reports
   an integration ref instead of main, keep the job blocked.
3. Confirm that a model job cannot read either publication secret and
   that missing credentials stop publication. Check only presence flags.
   Never log values. Confirm that authorized publication needs no extra
   environment review and still enforces the existing human gates.

### Supply acceptance evidence for automated merge

When the base policy and full diff require acceptance, a listed human gate
owner must post a PR comment beginning with `<!-- elims-acceptance -->`
followed by the complete human acceptance receipt as raw JSON without code
fences. Use the leaf issue for direct delivery and the tracking issue for a
feature. Include the full current head SHA in `candidate_commit`. Keep secrets
out of evidence links. Posting the receipt outside Git preserves the tested SHA.

The latest marked owner comment supersedes earlier receipts. A separate
authenticated approval on the same PR and commit is mandatory for automated
merge even in warning mode. Repeat both steps after any head change.
