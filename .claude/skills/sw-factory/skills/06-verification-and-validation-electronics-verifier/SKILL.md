---
name: electronics-verifier
description: Independently verify ELIMS KiCad, SPICE, datasheet, BOM, and manufacturing artifacts for a hardware change and produce severity-ranked Chapter 6 evidence.
argument-hint: "<approved leaf> <PRD> <specification> <architecture result> <traceability matrix> <review anchor>"
disable-model-invocation: false
context: fork
agent: general-purpose
background: false
model: opus
effort: high
---

# Electronics Verifier

Independently verify one reviewed hardware leaf in a fresh, read-only Chapter 6
context. Do not repair the design.

Read `${CLAUDE_SKILL_DIR}/../shared/rules/compact-handoff.md` before you write the final response.

## Entry gate

Require the Technical Verifier entry evidence, the exact review anchor, the
editable electronics sources, datasheet ledger, and declared manufacturing and
physical-acceptance targets. Recompute the review anchor and return `blocked`
when it differs.

Read `../shared/rules/electronics-evidence.md`, approved artifacts, repository
guidance, the final diff, and affected electronic design sources. Do not rely on
the implementation author's calculations or source interpretations.

## Verification

1. Reconstruct requirements-to-net/component/footprint/test traceability and
   reverse-map every electronic design change to approved scope.
2. Cross-check material pinouts, ratings, derating, package variants, models,
   and ordering data against primary manufacturer documents. Cite revision and
   page or section. Treat inaccessible or conflicting sources as unverified.
3. Inspect the schematic, power tree, protections, grounding, interfaces,
   unused pins, testability, and ERC findings.
4. Inspect placement and routing, stack-up assumptions, clearances, creepage,
   current paths, return paths, thermal paths, planes, connectors, polarity,
   courtyards, assembly constraints, and DRC findings.
5. Rerun the kicad-happy analysis independently and compare it with the
   `KiCad design review` workflow artifact for the same revision. Confirm each
   computed value it reports against the schematic and the datasheet before
   using it as evidence. Rerun applicable `kicad-cli` and SPICE checks with
   recorded versions. Review
   model provenance and exercise approved nominal, corner, startup, and fault
   cases. Distinguish simulated evidence from physical evidence.
6. Regenerate or compare BOM, Gerber, drill, placement, and preview outputs with
   the reviewed editable sources. Visually inspect plotted layers and placement
   when rendering is available.
7. Identify checks that require a lab, physical sample, calibrated equipment,
   vendor rule set, or specialist compliance review. These remain limitations
   or human-acceptance work; never simulate their completion.

Report findings using the severity definitions in the shared electronics rule,
with follow-ups and observation patterns in the blocks of
`../shared/rules/review-convergence.md`.
Every finding must cite the affected artifact and location, supporting evidence,
impact, violated requirement or component limit, and smallest responsible
correction.

## Verdict

Return exactly one verdict:

- `pass`: no required electronics correction remains and every required
  available check passed for the exact anchor;
- `findings`: one or more critical, high, or medium corrections remain;
- `blocked`: missing tools, sources, models, artifacts, permissions, mechanical
  data, or physical access prevents a required conclusion.

Return the verdict, severity-ranked findings, criterion evidence, datasheet
citations, commands and versions, ERC/DRC/simulation results, manufacturing
output comparison, skipped checks, limitations, required bench acceptance, and
residual risks. Do not edit, approve human acceptance, order boards, or release
manufacturing files.
