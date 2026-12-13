from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_workflow.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("validate_workflow", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_artifact(root: Path, relative: str, frontmatter: str, body: str = "") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True)
    path.write_text(f"---\n{frontmatter.strip()}\n---\n{body}", encoding="utf-8")
    return path


def test_accepts_consistent_frozen_prd(tmp_path: Path) -> None:
    module = load_script()
    path = write_artifact(
        tmp_path,
        "docs/product/requirements/approved/PRD-001.md",
        """
id: PRD-001
status: frozen
owner: product
approved_by: Ada
approved_at: 2026-11-28
frozen: true
frozen_by: Ada
frozen_at: 2026-11-28
freeze_reason: Approved baseline
""",
        "**Size result:** pass\n",
    )

    assert module.validate(tmp_path, [path]) == []


def test_rejects_inconsistent_frozen_prd(tmp_path: Path) -> None:
    module = load_script()
    path = write_artifact(
        tmp_path,
        "docs/product/requirements/approved/PRD-001.md",
        """
id: PRD-001
status: frozen
owner: product
approved_by: Ada
approved_at: 2026-11-28
frozen: false
""",
    )

    messages = [finding.message for finding in module.validate(tmp_path, [path])]

    assert any("must be used together" in message for message in messages)


def test_rejects_tracking_issue_ready_label(tmp_path: Path) -> None:
    module = load_script()
    path = write_artifact(
        tmp_path,
        "docs/product/issue-plans/ISSUE-PLAN-001.md",
        """
id: ISSUE-PLAN-001
status: proposed
owner: delivery
related_prd: PRD-001
issue_review: pending
""",
        "- **Type:** `tracking`\n- **Planned labels:** rdy-to-implement\n",
    )

    messages = [finding.message for finding in module.validate(tmp_path, [path])]

    assert any("tracking issue" in message for message in messages)


def test_completed_traceability_requires_base_commit(tmp_path: Path) -> None:
    module = load_script()
    path = write_artifact(
        tmp_path,
        "docs/product/traceability/ISSUE-001.md",
        """
id: TRACE-001
status: implementation-complete
leaf_issue: ISSUE-001
issue_plan: ISSUE-PLAN-001
related_prd: PRD-001
related_specifications: [SPEC-001]
base_commit: null
""",
        "| 5 | code-reviewer | 1 | pass | base | tree | report | 2026-11-28 |\n",
    )

    messages = [finding.message for finding in module.validate(tmp_path, [path])]

    assert "completed phase status requires 'base_commit'" in messages
