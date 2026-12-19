---
id: TRACE-301
title: Redact secrets from runner outputs
status: implementation-complete
leaf_issue: ISSUE-301
github_issue: 142
issue_plan: ISSUE-PLAN-003
related_prd: PRD-003
related_specifications: [SPEC-003]
related_decisions: [ADR-003]
branch: security/142-repository-redact-secrets-every-runner
base_commit: 77522f62c591793031af76857e43702f616854c5
policy_version: 1.8.0
workflow_profile: critical
run_manifest: artifacts/afk-delivery/142/run-manifest.json
created: 2026-12-18
updated: 2026-12-19
---

## Mapping

Paths below are relative to `.claude/skills/sw-factory/skills/shared/`.
The tests are in `tests/test_redact.py`. PR-6 and ADR-003 decision 1 apply throughout.

| Criterion | Approved behavior | Architecture constraints | Test locations | Production locations |
| --- | --- | --- | --- | --- |
| AC-10 | Replace known values and the three approved token formats in logs and comments. | Clean before writing or dispatch. | `test_session_log_and_report`, `test_failed_command_log_and_error_are_safe`, `test_comments_are_clean_at_dispatch`, `test_planning_and_feature_comments_are_clean_at_dispatch` | `scripts/afk_delivery.py` Runner, report_metrics, file_follow_ups, main and planning and feature call sites |
| AC-32 | Clean manifest events and snapshots, receipts and all uploads. Stop on residual secrets. | Keep resume and existing manifests readable. | `test_manifest_events_snapshot_and_resume`, `test_blocked_chapter_cleans_receipts_and_nested_uploads`, `test_scan_covers_whole_workflow_upload_and_preserves_binary_bytes`, `test_a_secret_still_present_at_the_final_scan_stops_the_chapter`, `test_dry_run_with_planted_pat` | `scripts/run_manifest.py` RunManifest, `scripts/afk_delivery.py` deliver_chapters, `scripts/redact.py` |
| Stream chunks | Replace a secret split across two events. | Preserve JSON lines. | `test_adjacent_stream_deltas_are_safe_when_reassembled`, `test_upload_rechecks_existing_split_session` | `scripts/session_stream.py` redact_stream and `scripts/redact.py` `_scan` |
| Escapes and compatibility | Clean reconstructed JSON and parser errors. Keep existing runs resumable. | AC-10 and AC-32 | `test_escaped_partial_json_is_clean_after_reassembly`, `test_cli_usage_errors_are_redacted`, `test_legacy_manifest_stays_resumable_after_upload_scan` | `scripts/session_stream.py` `_mask_deltas`, `scripts/redact.py` ArgumentParser, manifest_start and upgrade_start |
| AC-10 diagnostics and observations | Redact setup errors and decoded observation text. | Clean before logging or staging. | `test_preflight_failure_is_safe`, `test_nested_observation_is_clean_before_commit` | `scripts/redact.py` safe_cli and data, `scripts/afk_delivery.py` record_observations |
| AC-32 recovery | Distinguish identities with matching display text. | Preserve recovery checks. | `test_masked_branch_cannot_resume_a_different_run` | `scripts/run_manifest.py` RunManifest.open and load |
| AC-32 upload gate | Require a clean final scan, keep dry runs safe and decode escaped credentials. | ADR-003 decision 1 | `test_scan_cleans_escaped_json_and_jsonl`, `test_dry_run_preserves_existing_artifacts_and_receipts`, `test_workflow_requires_a_successful_scan`, `test_upload_output_requires_a_complete_scan`, `test_error_text_cannot_approve_upload` | `scripts/redact.py` `_scan`, `scripts/afk_delivery.py` Runner.finish_uploads and main, three artifact upload conditions |
| Repeat and offline | Preserve clean and already masked text without network or model calls. | Process locally. | `test_session_log_and_report`, `offline` fixture | `scripts/redact.py` text and data |

## Reverse mapping

| Production change | Justification type | Criterion or constraint | Reason |
| --- | --- | --- | --- |
| `scripts/redact.py` | criterion | AC-10, AC-32 | Apply the same policy to text, structured data and files. |
| `scripts/session_stream.py` | criterion | AC-10 | Handle secrets across deltas before storing logs. |
| `scripts/afk_delivery.py` | criterion | AC-10, AC-32 | Protect command diagnostics, comments, reports, chapter evidence, uploads and summaries. |
| `scripts/afk_planning.py`, `scripts/afk_feature.py` | criterion | AC-10, AC-32 | Protect public bodies and summaries written directly by these runners. |
| `scripts/run_manifest.py` | criterion | AC-32 | Persist safe event data and derive resumable snapshots. |
| `.github/workflows/elims-delivery.yml`, `elims-planning.yml`, `elims-feature.yml` | architecture-constraint | AC-32, ADR-003 decision 1 | Gate artifact upload on the final successful scan. |
| `docs/operations/afk-implementation.md` | technical-support | PR-6 | Explain redaction and the final scan to operators. |

## Phase verdicts

| Chapter | Phase | Run | Verdict | Anchor base | Anchor tree | Report | Date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | diagnostic-engineer | 1 | n/a | 77522f62c591793031af76857e43702f616854c5 | n/a | Planned security feature | 2026-12-18 |
| 5 | tdd-engineer | 1 | red | 77522f62c591793031af76857e43702f616854c5 | 7476584ddf6758d0e99159faa7ac90dea20dced7 | ref: refs/elims/red/ISSUE-301, command: `C:/Users/fabie/Documents/projets/elims/.worktrees/issue-142/.venv/Scripts/python.exe -m pytest -q --tb=short --basetemp=red-replay-tmp .claude/skills/sw-factory/skills/shared/scripts/../tests/test_redact.py`. Replay produced 12 assertion failures and 2 passing controls. | 2026-12-18 |
| 5 | implementation-engineer | 1 | green | 77522f62c591793031af76857e43702f616854c5 | a672d8425234a65a303bdf97421a4d36637804fb | `artifacts/checks/focused-142-20261218T185521-27628.log` (14 passed), Ruff and format passed. | 2026-12-18 |
| 5 | refactor-engineer | 1 | pass | 77522f62c591793031af76857e43702f616854c5 | 17d3cd91287efdc802c7414acf0528574e94dd22 | `artifacts/checks/refactor-142-after-20261218T185729-35952.log` (14 passed), annotated the accumulator. `git check-ignore` confirmed isolation of blocked output. | 2026-12-18 |
| 5 | code-reviewer | 1 | findings | 77522f62c591793031af76857e43702f616854c5 | 17d3cd91287efdc802c7414acf0528574e94dd22 | Upload after failed scan, escaped JSON and dry-run mutations. See correction log. | 2026-12-18 |
| 5 | implementation-engineer | 2 | green | 77522f62c591793031af76857e43702f616854c5 | 9a58058e7dffde31471a28b0d6f98d9b4ab47cff | `artifacts/checks/focus-142-20261218T190239-2920.log` (22 passed). | 2026-12-18 |
| 5 | refactor-engineer | 2 | no-change | 77522f62c591793031af76857e43702f616854c5 | 9a58058e7dffde31471a28b0d6f98d9b4ab47cff | `artifacts/checks/refactor-142-r1-*.log` (22 passed), Ruff, mypy on the module and actionlint passed. | 2026-12-18 |
| 5 | code-reviewer | 2 | findings | 77522f62c591793031af76857e43702f616854c5 | 9a58058e7dffde31471a28b0d6f98d9b4ab47cff | Decoded observation, setup diagnostics and masked resume identity. See correction log. | 2026-12-19 |
| 5 | implementation-engineer | 3 | green | 77522f62c591793031af76857e43702f616854c5 | 5cab030272d658a8fd6a1d70ba45ee3ed157cf9d | `artifacts/checks/focus-142-20261219T072536-17792.log` (27 passed), including all corrected cases. | 2026-12-19 |
| 5 | refactor-engineer | 3 | no-change | 77522f62c591793031af76857e43702f616854c5 | 5cab030272d658a8fd6a1d70ba45ee3ed157cf9d | `artifacts/checks/refactor-142-r2-*.log` (34 passed including manifest), Ruff, mypy and actionlint passed. | 2026-12-19 |
| 5 | code-reviewer | 3 | findings | 77522f62c591793031af76857e43702f616854c5 | 5cab030272d658a8fd6a1d70ba45ee3ed157cf9d | Fragmented JSON, invalid CLI arguments and legacy recovery. See correction log. | 2026-12-19 |
| 5 | implementation-engineer | 4 | green | 77522f62c591793031af76857e43702f616854c5 | ba87f4ad6ee7dcaf5782e43ae2f8e277ca036a6c | `artifacts/checks/focus-142-20261219T073017-11824.log` (30 passed), 37 including manifest recovery. Ruff and mypy passed. | 2026-12-19 |
| 5 | refactor-engineer | 4 | no-change | 77522f62c591793031af76857e43702f616854c5 | ba87f4ad6ee7dcaf5782e43ae2f8e277ca036a6c | `artifacts/checks/refactor-142-r3-*.log` (37 passed), Ruff, mypy and actionlint passed. | 2026-12-19 |
| 5 | code-reviewer | 4 | findings | 77522f62c591793031af76857e43702f616854c5 | ba87f4ad6ee7dcaf5782e43ae2f8e277ca036a6c | Existing upload files could contain split stream events. See correction log. | 2026-12-19 |
| 5 | implementation-engineer | 5 | green | 77522f62c591793031af76857e43702f616854c5 | ecc868c6648f14b3aaaf2c3c50dc5e5aed3b670d | `artifacts/checks/focus-142-20261219T073344-60684.log` (32 passed). Narrowed the existing message type for the new import in the upload scanner. Ruff and mypy passed. | 2026-12-19 |
| 5 | refactor-engineer | 5 | no-change | 77522f62c591793031af76857e43702f616854c5 | ecc868c6648f14b3aaaf2c3c50dc5e5aed3b670d | `artifacts/checks/refactor-142-r4-*.log` (42 passed), Ruff, mypy and actionlint passed. | 2026-12-19 |
| 5 | code-reviewer | 5 | pass | 77522f62c591793031af76857e43702f616854c5 | ecc868c6648f14b3aaaf2c3c50dc5e5aed3b670d | Independent re-review of the upload and fragment paths and affected outputs. | 2026-12-19 |
| 5 | code-reviewer | 6 | pass | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | Final re-review at HEAD 9e936dd: existing JSON stream files are sanitized regardless of filename. | 2026-12-19 |
| 6 | technical-verifier | 1 | fail | 77522f62c591793031af76857e43702f616854c5 | ecc868c6648f14b3aaaf2c3c50dc5e5aed3b670d | `artifacts/checks/technical-142-stream-20261219T073746-71288.log` retained split tokens in .log files. | 2026-12-19 |
| 5 | implementation-engineer | 6 | green | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | `artifacts/checks/focus-142-20261219T073827-70824.log` (36 passed). Four failures before the fix and six passing upload cases afterward. | 2026-12-19 |
| 6 | security-verifier | 1 | findings | 77522f62c591793031af76857e43702f616854c5 | ecc868c6648f14b3aaaf2c3c50dc5e5aed3b670d | Same filename-dependent check as technical verification. Superseded by round 5. | 2026-12-19 |
| 5 | refactor-engineer | 6 | no-change | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | `artifacts/checks/refactor-142-v1-*.log` (46 passed), Ruff, mypy and actionlint passed. | 2026-12-19 |
| 6 | technical-verifier | 2 | pass | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | `artifacts/checks/final-all-142-20261219T162918-17288.log` (588 passed, 14 skips), Red replay, focused and static checks passed. | 2026-12-19 |
| 6 | security-verifier | 2 | pass | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | Gitleaks 8.30.1, Trivy 0.76.2 and zizmor 1.32.0 passed for the final candidate. | 2026-12-19 |
| 6 | system-validator | 1 | pass | 77522f62c591793031af76857e43702f616854c5 | 61a79459ca17ad6e8398d209c77cd5e3b3c718c7 | `artifacts/checks/dryrun-142-20261219T073544-50972.log` confirms the planted-token dry run contains no raw value. | 2026-12-19 |

## Criterion evidence

The focused command is `python -m pytest -q --tb=short .claude/skills/sw-factory/skills/shared/tests/test_redact.py`.
The Red row records its replay in the temporary tree. The node IDs in Mapping
identify the corresponding assertions. The first 14 cases passed after Green.
The expanded suite passed 22 cases after the first review, 27 after the second,
30 after the third, 32 after the fourth and 36 after technical verification.

| Criterion | Red evidence | Green evidence | Verification and validation |
| --- | --- | --- | --- |
| AC-10 | Raw values in result JSON, command exceptions and comments at dispatch | All log, report, exception and comment comparisons passed. | See phase verdicts and the local delivery receipt. |
| AC-32 | Raw event metadata, receipt and upload bytes, dry-run branch output and a second session after a failed scan | Snapshot and resume checks passed. Both nested and sibling artifacts were cleaned. The residual case stopped before Chapter 6. | See phase verdicts and the local delivery receipt. |
| Stream chunks | Reassembled deltas contained three original values. | All three splits yielded a single mask. | See phase verdicts. |
| Repeat and offline | Already masked and harmless inputs passed as controls. | Both controls passed with process and socket guards enabled. | See phase verdicts. |

## Correction log

| Round | Finding | Source | Severity | Resolution | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | Upload could run after an interrupted or failed scan. | Code review | Critical | Each workflow now requires the successful scan output. Child processes do not inherit step output paths. Multi-line diagnostics stay in one output field. | `test_upload_output_requires_a_complete_scan`, `test_workflow_requires_a_successful_scan`, `test_error_text_cannot_approve_upload` |
| 1 | Escaped JSON could retain a token. | Code review | High | Clean decoded JSON literals during both passes. | `test_scan_cleans_escaped_json_and_jsonl` |
| 1 | Dry runs could change earlier evidence. | Code review | Medium | Skip mutating receipt and upload scans in dry runs. | `test_dry_run_preserves_existing_artifacts_and_receipts` |
| 2 | An observation could decode an escaped token. | Code review | Critical | Clean embedded JSON and the observation fields before recording them. | `test_nested_observation_is_clean_before_commit` |
| 2 | A tracker failure could expose stderr in a traceback. | Code review | High | Catch and mask CLI diagnostics. | `test_preflight_failure_is_safe` |
| 2 | Two masked branches could resume the same manifest. | Code review | High | Compare a digest of the original identity whenever redaction changed it. | `test_masked_branch_cannot_resume_a_different_run` |
| 3 | An escape could span tool input events. | Code review | High | Redact the joined field before writing its events. | `test_escaped_partial_json_is_clean_after_reassembly` |
| 3 | Invalid CLI arguments could appear in stderr. | Code review | Medium | Sanitize parser errors before printing. | `test_cli_usage_errors_are_redacted` |
| 3 | A legacy event had no comparison digest. | Code review | Medium | Derive it from the original identity before masking the event. | `test_legacy_manifest_stays_resumable_after_upload_scan` |
| 4 | Existing session files could keep split tokens. | Code review | High | Apply the same stream decoder during both upload passes. | `test_upload_rechecks_existing_split_session`, `fix4-142` log |
| 5 | The stream check depended on the filename. | Technical verification | High | Recognize potential JSON events by content on both passes. | `test_upload_rechecks_existing_split_session` for JSONL, plain logs and extensionless files, `fix5-142` log |

Each correction superseded the previous refactor verdict. Focused regressions
ran before each fix. See the `correction-142`, `guard-142`, `inject-142`,
`fix2-142`, `preflight-142`, `fix3-142` and `legacy-142` logs in `artifacts/checks/`. The combined suite
loads the manifest module twice. The collision test imports its exception
and manifest class from the same instance.

## Cross-cutting effects

| Effect | Required | Location | Evidence |
| --- | --- | --- | --- |
| Documentation | yes | `docs/operations/afk-implementation.md` | Strict MkDocs build |
| Configuration and migration | no | Existing environment variables and manifest schema | Resume test |
| Security and privacy | yes | Runner outputs and the final upload directory | Synthetic credentials, passive checks and independent review |
| Operations and rollback | yes | Isolated local candidate | `artifacts/afk-delivery/142/delivery-receipt.md` |

## Agent decisions

[AGENT-DECISION] D-1: How should the tests drive a chapter?

- Options: Use the existing execution callback or launch an external simulator.
- Choice: Inject a callback and use temporary files.
- Reason: It exercises dispatch and persisted outputs without external processes.
- Reversal: Change the fixtures in one test file.

[AGENT-DECISION] D-2: Where should a replacement appear across multiple deltas?

- Options: Coalesce a changed field in its first event or redistribute the marker across events.
- Choice: Keep each event and put the cleaned field in its first fragment when a match changes the field.
- Reason: This preserves event order, clean blocks and reassembled text, even for escaped JSON.
- Reversal: Adjust the internal delta substitution routine and rerun the split cases.

## Acceptance and merge readiness

Issue #142 has no leaf-level human gate. The owner accepts the complete feature
on its feature pull request. This local implementation supplies evidence for
the candidate only. Hosted CI and feature acceptance remain pending.
