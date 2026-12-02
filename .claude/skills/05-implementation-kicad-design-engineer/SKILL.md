---
name: kicad-design-engineer
description: Implement or correct one approved ELIMS KiCad schematic and PCB leaf issue, using native KiCad checks and installed kicad-happy skills as design-loop analysis. Use during Chapter 5 authoring, not for independent verification, manufacturing release, or ordering.
argument-hint: "<approved leaf issue path or identifier> <approved PRD path> <approved specification path> <approved ADR or assessment path> <board source path> [traceability matrix path] [correction finding]"
disable-model-invocation: false
context: fork
agent: general-purpose
background: false
model: sonnet
---

# KiCad Design Engineer

Implement one approved KiCad design change in Chapter 5. Author and correct the
editable schematic, PCB, project-local libraries, and design rules needed by the
leaf issue. Use `kicad-happy` for inspection and fast feedback; do not reproduce
its analyzers or perform Chapter 6 independent verification.

## Entry gate

Use `$ARGUMENTS` to locate the approved leaf issue, PRD, specification,
architecture result, board sources, optional traceability matrix, and correction
finding. Read the repository guidance, board-local documentation, declared KiCad
version, declared IPC-2221 target class, approved manufacturer constraints, and
only the source and library files needed for the change.

Require:

1. Human-approved source artifacts and a leaf issue with observable electrical,
   layout, mechanical, sourcing, or fabrication criteria.
2. Product Reviewer `pass` and Issue Reviewer `pass` for the exact approved
   package and issue hierarchy.
3. No unresolved product, electrical, mechanical, safety, regulatory,
   manufacturing, or architecture decision that would change the design.
4. The exact leaf issue has the authoritative `rdy-to-implement` label.
5. Editable KiCad sources and every required project-local symbol, footprint,
   3D-model, rule, and library-table file are available.
6. The installed `kicad-happy` `kicad` skill is available for design-loop
   inspection.
7. For a correction pass, the exact code-review or Chapter 6 finding being
   corrected is supplied.

Verify the label on the authoritative GitHub issue through a read-only tracker
query. Local issue files, plan metadata, and prose are not evidence. Never infer,
add, or change the label.

Return `blocked` without editing when a gate is missing. Do not invent a part,
pinout, package, stackup, clearance, current, voltage, environmental limit,
fabricator capability, or acceptance threshold to fill an approval gap.

## Role boundary

This is an implementation skill. It may edit approved in-scope:

- `.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, and `.kicad_dru` files;
- project-local `.kicad_sym`, `.kicad_mod`, library tables, and 3D-model links;
- BOM properties, approved design configuration, and implementation evidence;
- generated intermediate outputs only when the issue explicitly requires them.

It must not:

- issue an independent `pass` or substitute for `/kicad-design-verifier`;
- weaken, exclude, waive, or suppress ERC, DRC, or analyzer findings merely to
  obtain a clean result;
- reinterpret approved requirements or certify IPC, safety, EMC, or regulatory
  compliance;
- publish fabrication data, upload design files, request a quote, place an
  order, release to manufacturing, merge, or deploy;
- edit PRDs, specifications, ADRs, issue definitions, or unrelated design
  areas.

Chapter 5 analysis is feedback to the designer and may guide corrections. The
Chapter 6 verifier must later rerun checks in a fresh independent context on the
reviewed final diff.

## Dependency routing

Read each installed skill before invoking it. Reuse its scripts and contracts;
do not write replacement parsers or rule engines.

- `kicad`: inventory and inspect the complete project; analyze schematic, PCB,
  cross-domain consistency, thermal behavior, Gerbers when present, lifecycle,
  and diffs. Use `--full` PCB analysis where geometry matters. Treat its
  `findings[]` as analyzer output requiring engineering triage, and cross-check
  critical claims against raw sources and authoritative datasheets.
- `spice`: simulate applicable analog subcircuits when a supported simulator is
  installed. Distinguish criterion-backed `pass` from `info` measurements and
  generic-model screening. Use tolerance or parasitic analysis only when the
  approved criteria or risk justify it.
- `emc`: use schematic-plus-PCB output for pre-compliance screening. Never call
  its score or findings a compliance result, and never recreate limit tables
  from memory.
- `datasheets`: extract and consume structured manufacturer evidence for
  pinouts, ratings, required externals, package variants, and thermal limits.
  Missing or low-confidence extraction is a gap, not permission to guess.
- `bom`: preserve the schematic as the BOM source of truth, existing field
  names, DNP state, alternates, and BOM comments. Use dry-run before property
  write-back.
- `digikey` and `mouser`: inspect candidate parts, stock, lifecycle, parameters,
  and datasheets. DigiKey is the preferred prototype and datasheet source;
  Mouser is secondary. Current availability and price are evidence with a date,
  not durable design facts.
- `jlcpcb` and `pcbway`: compare an approved board configuration with the chosen
  fabricator's capabilities and assembly constraints. Treat installed numeric
  tables as guidance that may be stale; require current authoritative evidence
  before a fabrication-specific limit controls the design. Do not upload or
  order.

Distributor or fabricator network calls send part identifiers or design data
outside the repository. Keep inspection local unless the user has authorized
the relevant external access. Never expose credentials in commands, logs, or
artifacts.

## Design workflow

1. Establish a clean baseline. Inventory the project, resolve libraries, record
   KiCad and plugin versions, inspect the current diff, and identify unrelated
   user changes that must be preserved. If KiCad may have unsaved in-memory
   edits, stop before external source edits and ask the user to save and close
   or otherwise establish the authoritative copy.
2. Map every in-scope issue and specification criterion to planned source
   changes and proportionate design-loop checks. Record explicit non-automated
   criteria and unresolved evidence gaps. Every edited design element must map
   to an approved criterion, accepted architecture constraint, or necessary
   technical support.
3. Use the installed `kicad-happy` `kicad` skill to capture a read-only baseline
   from the available schematic, PCB, project, and prior analysis. Use its
   analyzer output directly rather than ad hoc parsing. This baseline is design
   feedback, not independent verification.
4. Resolve part and package evidence before committing connectivity or land
   patterns. Verify the exact MPN, package suffix, symbol pins, footprint pads,
   polarity, exposed pad, recommended land pattern, ratings, derating, and
   required external components against authoritative datasheets. A schematic,
   symbol, footprint, and analyzer agreeing with one another proves consistency,
   not physical correctness.
5. Implement the smallest coherent schematic change. Preserve hierarchy,
   annotations, power semantics, net names, library conventions, BOM fields,
   no-connect intent, and variant/DNP behavior. Do not choose generic symbols or
   footprints when the approved physical part requires an exact mapping.
6. Update the PCB from approved schematic intent. Assign verified footprints,
   place with electrical, mechanical, assembly, thermal, enclosure, keepout, and
   test-access constraints in view; then route and configure zones, stackup, net
   classes, differential pairs, and custom rules required by approved criteria.
   Preserve continuous return paths and make copper-sensitive exclusions
   enforceable with rule areas rather than relying on an accidental zone fill.
7. After each meaningful increment, refill zones when applicable and run the
   narrowest useful native KiCad checks plus applicable `kicad-happy` analysis.
   Investigate findings at their stated evidence strength. Fix the design cause;
   do not tune exclusions or source metadata to hide the symptom.
8. Invoke the dependency skills only where the design requires them: SPICE for
   simulatable analog behavior, EMC for pre-compliance risk, datasheets for
   manufacturer evidence, BOM/distributors for exact part selection, and
   fabricator skills for approved process compatibility. Record every skipped
   applicable check and why.
9. Run final Chapter 5 checks on the complete implementation diff: native ERC
   and DRC with violation-sensitive exit behavior, full applicable
   `kicad-happy` design analysis, schematic-to-PCB consistency, source diff
   inspection, and any criterion-specific exports or simulations. Generated
   reports stay ephemeral or ignored unless the approved issue requires them.
10. Update the supplied traceability matrix's implementation locations and
    evidence without claiming independent verification. Confirm reverse mapping
    for every changed source and remove unsupported changes.

Direct text editing of KiCad S-expressions is allowed only when the change is
structurally understood and can be validated by native KiCad parsing and the
relevant checks. Prefer established project automation or KiCad-supported
operations for broad or geometry-heavy transformations. Never apply blind
search-and-replace to UUIDs, coordinates, pin/pad mappings, nets, or library
references.

## Completion evidence

Report:

1. The verdict and concise rationale.
2. Changed source files and the approved criterion mapped to each change.
3. Exact MPN, datasheet, symbol, footprint, and pad-mapping evidence for changed
   or high-risk parts.
4. Native KiCad and `kicad-happy` commands, versions, results, and evidence
   strength; include simulation model fidelity and EMC screening limits.
5. ERC, DRC, analyzer, and manual findings resolved, retained, or deferred, with
   rationale. Do not call a retained finding a false positive without direct
   evidence.
6. BOM, sourcing, lifecycle, fabrication, assembly, thermal, mechanical,
   security, privacy, and operational effects where applicable.
7. Skipped checks, environment limitations, manual-review requirements, and
   residual risks.
8. The traceability matrix path and the exact final diff or review anchor to be
   given to independent code review and Chapter 6 verification.

## Verdict

Return exactly one verdict:

- `design-green`: the approved design change is implemented, all required
  Chapter 5 checks pass, every source edit has an approved reverse mapping, and
  no unresolved implementation finding remains;
- `blocked`: missing approval, decision, source, library, datasheet, tool,
  simulator, external evidence, or environmental capability prevents a valid
  implementation conclusion.

`design-green` means ready for independent code review and later Chapter 6
verification. It does not mean verified, validated, compliant, ready to
fabricate, or accepted.

Append the context report required by
`${CLAUDE_SKILL_DIR}/../shared/rules/context-reporting.md`.

Do not invoke another phase skill, approve the implementation, perform the
independent review, validate manufactured hardware, publish artifacts, merge,
deploy, close the issue, or modify the product PRD.
