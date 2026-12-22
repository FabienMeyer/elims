# Authentication

Authentication and authorization behavior must be specified before protected workflows are implemented. Specifications must identify actors, permissions, session behavior, audit requirements, sensitive data, and failure handling.

Production business routes return HTTP 503 until an approved identity and authorization implementation replaces `require_application_access`. Health and readiness probes remain available.

## Factory approval and acceptance

The factory checks the GitHub action and the revision it covers. A name, a date
or an approval status in a file cannot establish who acted. This rule concerns
factory gates only. It does not authorize access to application routes.

### Configuration and rollout

The owner controls these values in the trusted runner environment. A workflow
must explicitly pass its configuration to the process. This change leaves
workflows and repository settings untouched.

| Setting | Meaning |
| --- | --- |
| `ELIMS_AUTHENTICATED_GATES` | Only `1` enforces the checks. Any other value keeps the previous decision and warns when evidence is missing. |
| `ELIMS_GATE_OWNERS` | Comma- or whitespace-separated GitHub logins, matched without regard to case. An empty list authorizes nobody. |
| `ELIMS_AUTOMATION_LOGIN` | Dedicated automation login to exclude even if it appears in the owner list. Keep bot and service accounts out of that list. |
| `GITHUB_REPOSITORY` | Trusted GitHub repository in `owner/name` form. Local checks can use `GH_REPO` when this value is absent. |

Keep enforcement off until the owner completes Wave A validation. The read-only
checks use the GitHub CLI against github.com. The account needs read access to
contents, pull requests, reviews and issue events. Missing credentials, failed
queries and unbound evidence cannot authorize a strict gate. Never write a token
to a document or receipt.

### Approve a document

1. Open the approval pull request. Put its numeric identifier in the document's
   front matter, for example `gate_pr: 42`. Complete the approval fields and
   commit the final file before requesting approval.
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
