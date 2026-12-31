# ELIMS workflow reference

The ELIMS workflow moves one approved change through eight chapters. The
canonical executable policy is `.claude/skills/sw-factory/skills/shared/workflow_policy.py`.
Skills interpret specialist evidence; they do not redefine risk exceptions,
status transitions, or minimum evidence.

| Chapter | Outcome | Automated evidence | Human gate |
| --- | --- | --- | --- |
| 1. Discovery | Assessed change and focused PRD | Profile and evidence contract | PRD approval |
| 2. Definition | Specification and architecture result | Acceptance-to-evidence mapping | Definition approval |
| 3. Product validation | Independently reviewed package | Policy and planted-case checks | Required findings resolved |
| 4. Delivery planning | Approved, published leaf graph | Dependencies, ownership, retry budget, per-leaf factors | Owner review of the plan PR for protected paths or when authenticated gates are enforced |
| 5. Implementation | Reviewed implementation | TDD, traceability, review anchor | Independent code review |
| 6. Verification | Verified and agent-validated candidate | Evidence receipt and confidence assessment | Medium confidence or blockers |
| 7. Documentation | Reviewed reader-facing documentation | Impact, freshness, and drift assessment | Required documentation findings |
| 8. Acceptance | Accepted or explicitly waived feature (or leaf in leaf mode) | Exact-commit acceptance and merge readiness | Human execution once per feature unless policy permits waiver |

Hardware changes add two specialist passes to the same chapter gates:
`/electronics-design-engineer` implements the approved KiCad/SPICE and
manufacturing artifacts in Chapter 5, and `/electronics-verifier`
independently checks datasheets, ERC/DRC, simulations, BOM, and fabrication
outputs in Chapter 6. Hardware evidence cannot waive physical human acceptance.

Both passes use kicad-happy (`aklofas/kicad-happy` `v3.0.2`), enabled as a
project Claude Code plugin pinned to commit
`6b9767e19979cdef91631573753b1547efdbeab9`, for schematic, PCB, SPICE, EMC, and thermal
analysis. The `KiCad design review` workflow runs the same analysis on every
pull request that changes KiCad files, comments the report, keeps the JSON as
evidence, and fails on a critical finding. For dense or BGA boards, the
optional `pcb-router` MCP server runs a route-and-DRC loop of at most five
rounds; pin swaps and part moves always go to the human. See
`.claude/skills/sw-factory/skills/shared/rules/electronics-evidence.md`.

## Tool guards

The MCP hook checks exact server and tool names. Unknown pairs are
denied in local and unattended sessions. The reviewed pairs are:

- `playwright` with the browser operations in `PLAYWRIGHT_TOOLS` in
  `guard_mcp.py`. Navigation is limited to loopback HTTP and HTTPS.
  Browser evaluation and code execution are excluded in every environment.
- `context-mode` and `plugin_context-mode_context-mode` with `ctx_index`,
  `ctx_search`, `ctx_resume` and `ctx_stats`. Indexing remains limited to
  local text or individual non-secret files.
- `kicad` with `get_board_info` and `list_nets`. Optional router operations
  require a separate local process outside the guarded session.

The shell hook denies command substitution markers, eval, source, dot
sourcing, inline interpreter -c commands, env options and inline Git
aliases. Literal substitution markers can also trigger a refusal. Use
reviewed script files and direct commands. The hooks inspect tool requests
and cannot observe every action inside another process. Separating the
model session from trusted publication provides the credential boundary.

## Owner rollout checklist

Follow [the tracking issue](https://github.com/FabienMeyer/elims/issues/141)
in the order below. These are owner actions. A merged implementation PR
does not establish that an operational step has passed.

1. Before ISSUE-307, install a repository-scoped GitHub App or dedicated
   bot and verify access to the user-owned Project. Store credentials as
   repository secrets. Keep the classic PAT until the replacement is
   validated. Before removing the secret, migrate the remaining consumers
   listed under [trusted publication](authentication.md#trusted-publication).
2. Deliver ISSUE-302, ISSUE-304, ISSUE-305, ISSUE-307, ISSUE-312 and
   ISSUE-322 locally. Keep workflow write permission out of automation.
   An automated push of these workflow edits can leave a delivery slot
   occupied until the owner intervenes.
3. Before Wave A acceptance, verify the classic PAT lacks the `workflow`
   scope. Save the scope check before retirement. If the token is already
   retired, use retained evidence or mark the check unverified.
4. Before Wave A system validation, protect `integration/*` against deletion
   and force pushes. Check this ruleset independently of protection on `main`.
5. After Wave A acceptance, set `ELIMS_GATE_OWNERS` and decide when to
   enforce authenticated gates. After Wave B validation, qualify durable
   recovery before enabling it. Verify the effective process settings in
   the [configuration table](authentication.md#configuration-and-rollout).
6. As a precaution from ISSUE-302 through ISSUE-326, keep unrelated
   `.claude/` and `.github/workflows/` changes out of the integration branch.

## Automation boundary

The planning runner executes Chapters 3–4 after the human definition approval
and stops if a decision changes approved scope or behavior, accepts a new
risk, or lowers a profile. With authenticated gates enabled, every plan
requires owner review. Otherwise, policy approval is available only when
the Parallel ownership table lists no protected paths.

For example, a leaf that owns `.github/workflows/build.yml` must declare
`infrastructure` in its Change factors. Configure `ELIMS_GATE_OWNERS`,
prepare the final plan with `/approve --gate-pr <number>`, and obtain
an authenticated owner review of that exact PR head before publication.
An issue label or a policy approval cannot grant this exception. For an
already published plan, delivery checks each affected leaf before starting
a model session. If the check fails, correct the plan and obtain review
before retrying. Other leaves keep their existing scope. The final diff
check still applies, including to tooling changes in the root
`pyproject.toml` where project metadata alone is exempt.

The AFK runner can execute Chapters 5–7 and prepare Chapter 8. It can continue
past a gate only when the policy, receipts, anchors, and run manifest agree.
It cannot approve requirements, lower a profile, resolve its own blocker,
simulate human acceptance, authorize production access, or waive sensitive
evidence.

A `risk:low` or `risk:medium` label is only one waiver input. Human acceptance remains required
when the approved profile or factors require it, including significant,
critical, UI, hardware, security, privacy, authorization, migration,
production, or infrastructure changes.

### Trusted checkout and cache policy

For a PR targeting `main`, the merge job runs the base revision of `flow.py`.
For integration targets it checks out `refs/heads/main` and passes the
integration base SHA to the merge check as data. It rejects other targets
before minting the App token. This exception to the literal base SHA rule
in SPEC-003 AC-3 requires owner review. The reusable configuration job
reads its scripts and settings from `main`. The status job
runs `status.py` from `main`. Learn, report, label waves and main guard also
check out `main`. Main guard builds a revert in a separate worktree so the
project helper continues to execute from the original checkout.

Delivery pins authorization, sessions and publication to the event SHA on `main`.
Authorization checks the automation identity and Project access before any
model session in delivery, planning and feature workflows. Each session has read-only
GitHub permissions and no persisted checkout credential. A separate publication
job receives the [chapter handoff](afk-implementation.md#delivery-jobs-and-handoff),
validates it outside the base checkout and owns remote writes. A failed session
still schedules its publisher after maintainer authorization. Only the publisher
may select the next chapter and its starting head.

Automation, documentation and release jobs disable the setup-uv cache.
The runner removes `GITHUB_OUTPUT`, `GITHUB_STEP_SUMMARY`, `GITHUB_ENV` and
`GITHUB_PATH` from child environments. This limits accidental writes and
does not replace job isolation. Jobs using setup-node also disable
automatic package-manager caching. Do not add cache save or restore steps.
Planning and feature use the same pinned checkout, read-only session and
separate publisher. The workflow inventory allows no mixed credential job.
The publisher prepares issues from the reviewed plan or opens the feature
pull request after validating the acceptance handoff. See the
[operations guide](afk-implementation.md#feature-mode).

Run `test_workflow_lint.py` with the quality dependency group installed.
Static checks cover the checked-in workflow definitions. Hosted evidence
must still show which code ran when a pull request changed both scripts.

## Durable evidence

The [documentation structure](../structure.md) defines ownership, lifecycle
directories, and the difference between planning artifacts and reader-facing
component documentation.

| Evidence | Location |
| --- | --- |
| Change brief and profile | `docs/product/changes/` |
| Product requirement | `docs/product/requirements/<state>/` |
| Cross-component specification | `docs/specifications/<state>/` |
| System architecture decision | `docs/decisions/<state>/` |
| Reviewed issue plan | `docs/product/issues/<state>/` |
| Product workflow state | `docs/product/workflows/<PRD-ID>/workflow.md` |
| Traceability matrix | `docs/product/traceability/` |
| Chapter 6 receipt and assessment | `docs/product/traceability/ISSUE-<number>-ch06*.json` |
| Human decision on Chapter 6 limitations | `docs/product/traceability/ISSUE-<number>-limitations.json` |
| Required security receipt | `docs/product/traceability/ISSUE-<number>-security.json` |
| Chapter 7 receipt and assessment | `docs/product/traceability/ISSUE-<number>-ch07*.json` |
| Human acceptance | `docs/product/traceability/ISSUE-<number>-acceptance.json` |
| Append-only recovery state | `artifacts/afk-delivery/<number>/` |

Receipts are bound to the current policy, approved profile and factors, and
the relevant review anchor or candidate commit. Changing the candidate after a
pass invalidates the dependent evidence.

## Deterministic checks

```powershell
uv run python .claude/skills/sw-factory/skills/shared/scripts/workflow_evals.py
uv run python .claude/skills/sw-factory/skills/shared/scripts/delivery_evals.py
uv run python .claude/skills/sw-factory/skills/shared/scripts/validate_workflow.py
uv run pytest -q .claude/skills/sw-factory/skills/shared/tests
```

The product evaluations plant classification and evidence omissions. The
delivery evaluations plant stale anchors, non-documentation mutations,
unsafe acceptance waivers, and acceptance for an old commit.

## Security verification modes

The Chapter 6 security verifier routes passive checks from the changed
surfaces: Gitleaks and Trivy filesystem scanning form the baseline; zizmor is
required for GitHub workflow changes; OSV-Scanner is required for dependency
lock changes; and Trivy image scanning is required for container changes.
Scanner evidence records versions, reports, and advisory database timestamps.
Exceptions need a human owner, rationale, and expiry.

Nuclei, Strix, DAST, service fuzzing, exploit reproduction, and probes against
a running target are active security tests. They are excluded from the normal
AFK authorization. They require a separate human-approved scope naming the
target, environment, techniques, rate and budget limits, expiry, retention,
and emergency stop. Production is never an implied target.

## Merge conditions

A leaf candidate can merge only when the pull request head is unchanged,
required CI succeeds on that head, Chapter 6 is `high/pass` or a human accepted
its limitations with `/accept-limitations`, Chapter 7 passes, no blocker
remains, and Project status is `Ready to merge`. In feature mode the leaf merges into the plan's integration branch, and the feature pull request
merges to `main` only when every leaf is completed, CI succeeds on its head,
and the required human acceptance is recorded for the tracking issue and that
head. In leaf mode the required acceptance is recorded for the leaf and its
commit. The merge workflow uses a matching-head
merge to prevent a later push from inheriting an earlier authorization.

### Integration merge failures

For a leaf targeting an integration branch, ELIMS merge checks the current
pull request, the exact head's CI result and the Project status before a
squash merge. If the integration tip moves, it requests one branch update
against the expected leaf head. The replacement commit must have the original
leaf and the observed integration tip as its two parents, in that order.
The workflow waits for CI on that commit before retrying. A second tip change
stops the merge. The workflow never checks out the pull request head.

A conflicting pull request produces a `merge-conflict` delivery note.
Other failures such as failed CI, unexpected head changes or an exhausted
retry produce `integration-failure`. The job requests a transition from
`Ready to merge` to `Blocked` even if commenting fails. The issue stays open.

The scheduler releases the slot only when the latest trusted delivery note
has one of those classes and the Project confirms `Blocked`. The ready label
keeps the failed leaf out of the next wave. The default parallel limit stays
at one. If either write failed, reconcile the note and Project status before
resuming. Resolve the failure, recheck the candidate and restore readiness
before requesting another merge.

### Final merge validation

Before merging into main, the merge job checks the candidate against the
trusted plan, changed paths (including rename sources) and chapter assessments.
Feature delivery also requires merged leaf pull requests in the integration
history. Where acceptance applies, follow the
[owner receipt procedure](authentication.md#supply-acceptance-evidence-for-automated-merge).
Incomplete evidence stops the merge.
