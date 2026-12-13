"""Tests for Chapter 7 documentation impact and drift gates."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "assess_documentation.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("assess_documentation", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


documentation = load()


def receipt() -> dict:
    return {
        "policy_version": documentation.POLICY_VERSION,
        "workflow_profile": "significant",
        "factors": ["user-interface"],
        "implementation_anchor": "implementation-tree",
        "documentation_anchor": "documentation-tree",
        "implementation_files": ["frontend/src/view.ts"],
        "documentation_files": ["frontend/docs/view.md"],
        "actors": {"writer": "writer", "reviewer": "reviewer"},
        "writer_verdict": "documented",
        "reviewer_verdict": "pass",
        "coverage": {"user-guidance": ["frontend/docs/view.md"]},
        "validation_commands": ["mkdocs build --strict"],
        "not_applicable_reason": "",
    }


def test_complete_documentation_receipt_passes() -> None:
    result = documentation.assess(
        receipt(),
        expected_profile="significant",
        expected_factors=["user-interface"],
        expected_implementation_anchor="implementation-tree",
        expected_documentation_anchor="documentation-tree",
        expected_documentation_files=["frontend/docs/view.md"],
    )
    assert result.action == "pass"
    assert result.required_deliverables == ("user-guidance",)


@pytest.mark.parametrize(
    ("files", "factors", "expected"),
    [
        (["backend/app/api/sample.py"], [], ("api-or-behavior-reference",)),
        (["packages/elims-cli/src/main.py"], [], ("cli-reference",)),
        (["compose.yml"], [], ("operations-and-configuration",)),
        (["backend/migrations/001.py"], [], ("migration-and-rollback",)),
    ],
)
def test_impact_inference(files: list[str], factors: list[str], expected: tuple[str, ...]) -> None:
    assert documentation.required_deliverables(files, factors) == expected


def test_stale_anchor_missing_coverage_and_non_docs_block() -> None:
    value = receipt()
    value["documentation_anchor"] = "stale"
    value["documentation_files"] = ["frontend/src/changed.ts"]
    value["coverage"] = {}
    result = documentation.assess(value, expected_documentation_anchor="documentation-tree")
    assert result.action == "block"
    assert any("anchor" in item for item in result.blockers)
    assert any("non-documentation" in item for item in result.blockers)
    assert any("coverage" in item for item in result.blockers)


def test_not_applicable_is_allowed_only_without_inferred_impact() -> None:
    value = receipt()
    value.update(
        {
            "factors": ["internal-reversible"],
            "implementation_files": ["packages/elims-utils/src/internal.py"],
            "documentation_files": [],
            "writer_verdict": "not-applicable",
            "coverage": {},
            "validation_commands": [],
            "not_applicable_reason": "The internal refactor changes no reader-facing contract.",
        }
    )
    assert documentation.assess(value).action == "pass"
    value["factors"] = ["public-behavior"]
    assert documentation.assess(value).action == "block"


def test_writer_and_reviewer_must_be_independent() -> None:
    value = receipt()
    value["actors"]["reviewer"] = "writer"
    assert documentation.assess(value).action == "block"


def test_malformed_receipt_fails_closed() -> None:
    value = receipt()
    value["validation_commands"] = "mkdocs"
    with pytest.raises(documentation.DocumentationReceiptError, match="validation_commands"):
        documentation.assess(value)
