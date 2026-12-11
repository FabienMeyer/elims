# Documentation structure

ELIMS separates product intent, delivery evidence, system guidance, and
component-owned documentation. Put a document in the folder that owns its
subject. Do not copy component documentation into the root `docs/` directory.

The reader-facing navigation is intentionally small: README, Configure,
Workflow, Frontend, Backend, Packages, Project artifacts, and Licenses. The
repository map below shows where the source documents behind those sections
live.

## Repository map

```text
docs/
|-- index.md                    Documentation portal
|-- structure.md                This ownership and placement guide
|-- product/                    Product intent and delivery control records
|   |-- vision.md               Long-term product direction
|   |-- principles.md           Product-wide decision principles
|   |-- roadmap.md              Approved product direction
|   |-- glossary.md             Terms shared by multiple capabilities
|   |-- changes/<CHANGE-ID>/    Change brief and change-specific risk material
|   |-- requirements/           Product requirements by lifecycle state
|   |-- issues/                 Delivery issue plans by lifecycle state
|   |-- workflows/<PRD-ID>/     Orchestration state for one product package
|   `-- traceability/           Delivery evidence and acceptance receipts
|-- specifications/            Cross-component behavior by lifecycle state
|-- decisions/                 System-wide ADRs and no-ADR assessments
|-- architecture.md            Current system-level architecture
|-- components/                Aggregate component entry points
|-- packages/                  Aggregate Python-package entry points
|-- operations/                Development, deployment, recovery, and releases
|-- contributing/              Contribution conventions
`-- agents/                    Human-facing agent workflow guidance

backend/docs/                  Canonical backend documentation
frontend/docs/                 Canonical frontend documentation
packages/<package>/docs/       Canonical documentation for one Python package
```

The root MkDocs build exposes component-owned files under generated site paths
such as `components/backend/`, `components/frontend/`, and
`packages/elims-utils/`. These paths exist in the built site; they are not
additional source directories under `docs/`. Edit the owning component folder.

## Where a document belongs

| Document or subject | Canonical location |
| --- | --- |
| Product vision, principles, roadmap, or shared terminology | `docs/product/` |
| Assessed change and change-specific risk material | `docs/product/changes/<CHANGE-ID>/` |
| Product requirement document | `docs/product/requirements/<state>/` |
| Cross-component behavioral specification | `docs/specifications/<state>/` |
| Component-only behavioral specification | `<component>/docs/specifications/<state>/` |
| System-wide architecture decision | `docs/decisions/<state>/` |
| Component-only architecture decision | `<component>/docs/decisions/<state>/` |
| Delivery issue plan | `docs/product/issues/<state>/` |
| Product-workflow orchestration record | `docs/product/workflows/<PRD-ID>/workflow.md` |
| Verification, documentation, or acceptance receipt | `docs/product/traceability/` |
| Current backend, frontend, or package behavior | The component's own `docs/` folder |
| Repository-wide operation or contributor guidance | `docs/operations/` or `docs/contributing/` |

`<component>` means `backend`, `frontend`, or `packages/<package>`. A document
that affects several components belongs at the system level. A document that
only explains one component belongs beside that component's code.

## Lifecycle directories

Lifecycle folders describe review state; they are not topic categories.

| Artifact | States | Transition meaning |
| --- | --- | --- |
| PRD | `draft`, `approved`, `superseded` | Human product approval moves a draft to `approved`. Replaced PRDs move to `superseded`. |
| Specification | `proposed`, `approved`, `implemented`, `superseded` | Definition approval moves a proposal to `approved`. Verified delivery can move it to `implemented`. |
| ADR | `proposed`, `accepted`, `superseded` | Human architecture acceptance moves a proposal to `accepted`. |
| No-ADR assessment | `assessments` | Records why no new ADR is required. |
| Issue plan | `proposed`, `approved` | The human definition approval authorizes the reviewed plan; the planning runner records it as the plan's policy approval (`approval_basis`). |

Move an artifact only through its workflow gate. Directory placement is not
evidence of approval by itself; the artifact metadata must record the decision.

## One change across the structure

A typical cross-component change produces linked artifacts in this order:

1. `docs/product/changes/<CHANGE-ID>/brief.md`
2. `docs/product/requirements/draft/<PRD-ID>-<name>.md`
3. `docs/specifications/proposed/<SPEC-ID>-<name>.md`
4. `docs/decisions/proposed/<ADR-ID>-<name>.md` or a no-ADR assessment
5. `docs/product/issues/proposed/<ISSUE-PLAN-ID>-<name>.md`
6. `docs/product/traceability/` receipts during delivery
Approval moves the relevant artifacts to their approved or accepted lifecycle
folders. Reader-facing implementation documentation remains in the affected
component folders; it is not stored with the planning artifacts.

## Naming rules

- Use the stable artifact identifier in workflow filenames.
- Keep all change-specific supporting material inside its `<CHANGE-ID>` folder.
- Use lowercase descriptive names for ordinary guidance pages.
- Link to the canonical source instead of creating a duplicate.
- Do not create root `docs/backend/`, `docs/frontend/`, or package-content
  copies. MkDocs generates their aggregate site paths from component sources.
