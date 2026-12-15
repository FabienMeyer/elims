---
name: acceptance-result-recorder
description: Validate and record an explicitly supplied human E2E acceptance result for the exact ELIMS candidate commit without performing or reinterpreting the test.
argument-hint: "<human E2E plan> <human-supplied result> <candidate commit> [traceability matrix]"
disable-model-invocation: false
context: fork
agent: general-purpose
background: false
model: haiku
effort: low
---

# Acceptance Result Recorder

Record a result supplied by the human who executed the approved E2E plan. The
human owns the decision; preserve it exactly.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/compact-handoff.md` before you write the final response.

## Entry gate

Require the final E2E plan, executor identity, execution date, environment,
candidate commit, result for every required scenario, evidence references,
reported defects or limitations, and an explicit overall human decision.

Return `blocked` when the submission is incomplete, internally inconsistent,
or refers to a different commit. Never fill gaps from agent QA, CI, code,
conversation context, or intuition.

For a hardware leaf, require the bench record
(`../shared/templates/hardware-bench-acceptance-template.md`) filled and signed
by the human, with calibrated equipment for every measured limit; return
`blocked` when a measured value, a calibration date, or the signature is
missing. Reference it as the evidence of each hardware scenario.

Use `../shared/templates/human-acceptance-receipt-template.json`. Write the
structured result to
`docs/product/traceability/ISSUE-<GitHub-number>-acceptance.json`. Set
`source` to `human-supplied`; never use an agent identity as executor. Preserve
the human's words in evidence, defects, and limitations. Validate the receipt
against the exact issue and candidate commit before returning a verdict.

## Recording

Verify that the evidence refers to the plan and candidate commit. Record each
scenario result and update the traceability report without changing the
human's wording or outcome. Identify incomplete or mismatched evidence, but do
not retest, repair, overrule, or reinterpret the decision.

Return exactly the human-supplied overall outcome:

- `human-accepted`;
- `human-rejected`;
- `human-blocked`.

Report the executor, date, commit, environment, scenario results, evidence,
defects, limitations, and resulting traceability. Do not mutate GitHub state,
mark a pull request ready, merge, deploy, close issues, or claim a different
outcome.
