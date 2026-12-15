---
name: documentation-drift-reviewer
description: Compare selected ELIMS specifications, ADRs, package documentation, or READMEs with the current implementation and report material divergence. Use on explicit drift or consistency checks; this is diagnostic and not a delivery gate.
argument-hint: "<document path or directory> [implementation baseline or scope]"
disable-model-invocation: true
context: fork
agent: Explore
background: false
model: sonnet
---

# Documentation Drift Reviewer

Detect material divergence between selected documents and the implementation in
a fresh, read-only context. Produce evidence; do not edit documents or code.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/compact-handoff.md` before you write the final response.

## Inputs

Require a document path or directory and enough lifecycle context to distinguish
approved intended behavior from behavior claimed to be implemented. If the
scope or implementation baseline is ambiguous, return `blocked` and identify
what is missing.

Read the selected documents, their explicit local references, relevant source
symbols and tests, repository guidance, and
`${CLAUDE_SKILL_DIR}/../shared/rules/review-convergence.md`. Do not treat an
approved future requirement as drift merely because its delivery is not yet
complete.

## Comparison

For each material claim, locate current implementation evidence and classify
only differences:

- `document-ahead`: the document claims current implementation that is absent
  or incomplete;
- `code-ahead`: implemented externally observable behavior or a material
  architecture choice is missing from the maintained documentation;
- `contradiction`: document and implementation describe incompatible behavior;
- `stale-reference`: a named path, symbol, command, setting, or dependency no
  longer exists or has materially changed;
- `unverified`: the available repository evidence cannot establish the claim.

Ignore prose style and harmless internal implementation differences. Apply the
materiality threshold and adaptive lenses from the convergence rule. For each
reported difference, give the document location, implementation evidence,
user or operator impact, lifecycle state, and smallest responsible follow-up.

## Result

Return exactly one result:

- `no-material-drift`;
- `material-drift`;
- `blocked`.

The report lists scope, baseline, differences by classification, documents with
no material drift, unchecked areas, and residual uncertainty. It is diagnostic:
do not change a phase verdict, reopen a frozen artifact, create a correction
loop, or mutate any file or external system. A human or the owning workflow
decides whether a reported difference requires action.
