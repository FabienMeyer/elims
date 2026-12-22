"""Bind a delivery to the exact inputs used to recover its RunManifest."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from run_manifest import RunManifest, artifact_hashes


def open_checkpoint(root: Path, log_dir: Path, leaf: dict[str, Any], base: str) -> RunManifest:
    identity = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "base": base,
        "policy_version": leaf["policy_version"],
        "workflow_profile": leaf["workflow_profile"],
        "risk": leaf["risk"],
        "artifacts": artifact_hashes(
            root,
            [leaf["plan"], leaf["prd"], leaf["specification"], leaf["architecture"]],
        ),
    }
    if login := os.environ.get("ELIMS_AUTOMATION_LOGIN"):
        identity["automation"] = {"mode": os.environ.get("ELIMS_AUTOMATION_MODE", "unknown"), "login": login}
    return RunManifest.open(log_dir, identity)
