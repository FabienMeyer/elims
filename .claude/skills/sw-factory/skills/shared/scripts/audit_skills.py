"""Audit ELIMS skill structure, policy versions, templates, and stale rules."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1]
SKILLS = SHARED.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION  # noqa: E402

DEPRECATED = (
    "A `risk:low` leaf does not enter Chapter 8",
    "risk:low: ready to merge",
)


def audit(root: Path = SKILLS) -> list[str]:
    findings: list[str] = []
    names: dict[str, Path] = {}
    for path in sorted(root.glob("[0-9][0-9]-*/SKILL.md")):
        text = path.read_text(encoding="utf-8")
        folder = path.parent.name
        if not re.fullmatch(r"0[1-8]-.+", folder):
            findings.append(f"{path}: folder must start with chapter 01 through 08")
        match = re.search(r"^name:\s*([^\s]+)\s*$", text, re.MULTILINE)
        if not match:
            findings.append(f"{path}: missing frontmatter name")
        else:
            name = match.group(1)
            if name in names:
                findings.append(f"{path}: duplicate skill name {name} also used by {names[name]}")
            names[name] = path
        if "disable-model-invocation:" not in text or "model:" not in text:
            findings.append(f"{path}: missing invocation or model declaration")
        for phrase in DEPRECATED:
            if phrase in text:
                findings.append(f"{path}: contains deprecated policy phrase: {phrase}")

    templates = SHARED / "templates"
    for path in sorted(templates.iterdir()):
        if path.suffix == ".json":
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as error:
                findings.append(f"{path}: invalid JSON: {error}")
                continue
            if isinstance(value, dict) and "policy_version" in value and value["policy_version"] != POLICY_VERSION:
                findings.append(f"{path}: policy_version is not {POLICY_VERSION}")
        elif path.suffix == ".md":
            match = re.search(r"^policy_version:\s*(\S+)\s*$", path.read_text(encoding="utf-8"), re.MULTILINE)
            if match and match.group(1) != POLICY_VERSION:
                findings.append(f"{path}: policy_version is not {POLICY_VERSION}")
    return findings


def main() -> int:
    findings = audit()
    if findings:
        print("\n".join(findings))
        return 1
    print(f"skill audit passed: {len(list(SKILLS.glob('[0-9][0-9]-*/SKILL.md')))} skills, policy {POLICY_VERSION}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
