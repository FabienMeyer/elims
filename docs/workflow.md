# ELIMS workflow

ELIMS separates product intent, behavioral definition, architecture, delivery
planning, implementation, verification, documentation, and human acceptance.
The [workflow reference](operations/workflow-reference.md) defines the eight
chapters and their gates.

## Product and delivery flow

1. Record the assessed change under `docs/product/changes/`.
2. Shape and approve one focused product requirement document.
3. Define observable behavior in a specification.
4. Record the architecture decision or the no-ADR assessment.
5. Independently review the product package.
6. Shape, review, approve, and publish the delivery issue plan.
7. Implement and verify each approved leaf issue.
8. Review reader-facing documentation and perform required human acceptance.

Use the [documentation structure](structure.md) to select the canonical folder
and understand artifact lifecycle states. Browse the resulting artifacts under
[Project artifacts](project-artifacts.md).

## Workflow areas

| Area | Purpose |
| --- | --- |
| [Project artifacts](project-artifacts.md) | Product, PRD, specification, ADR, issue-plan, and evidence documents |
| [Documentation structure](structure.md) | Canonical ownership and lifecycle folders |
| [Workflow reference](operations/workflow-reference.md) | Chapters, gates, evidence, and merge conditions |
| [AFK implementation](operations/afk-implementation.md) | Automated Chapters 5 through 7 |

The `.claude/skills/elims-factory/skills/` directory contains the executable agent workflow. The
documents here explain its artifact ownership, gates, and operational use.

The workflow ships as the `elims-factory` Claude Code plugin. Interactive
sessions in this repository load it as a skills-directory plugin after you
accept the workspace trust dialog. The AFK runners pass `--plugin-dir`, because
headless sessions do not load project plugins. The delivery-gate and MCP guard
hooks stay registered in `.claude/settings.json`, so the gates hold even if the
plugin does not load. The plugin also adds advisory helpers adapted from
everything-claude-code: the `/stack-review` and `/build-fix` skills, the
`backend-reviewer`, `frontend-reviewer`, and `build-error-resolver` agents, a
hook that blocks edits to checker settings (`ELIMS_ALLOW_CONFIG_EDITS=1`
allows them), and a frontend type check when Claude stops. These helpers never
replace a delivery gate.
