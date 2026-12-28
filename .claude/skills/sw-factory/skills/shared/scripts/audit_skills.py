"""Audit ELIMS skill structure, policy versions, templates, and stale rules."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import yaml

SHARED = Path(__file__).resolve().parents[1]
SKILLS = SHARED.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION  # noqa: E402

DEPRECATED = (
    "A `risk:low` leaf does not enter Chapter 8",
    "risk:low: ready to merge",
)


# ELIMS profile for the pinned plugin, including the legacy command directory.
COMMON = {"name", "description", "model"}
COMMAND = COMMON | {"argument-hint", "allowed-tools", "disable-model-invocation"}
FIELDS = {
    "command": COMMAND,
    "skill": COMMAND | {"agent", "context", "background", "effort", "user-invocable", "license", "compatibility"},
    "agent": COMMON | {"tools", "disallowedTools", "skills", "permissionMode", "maxTurns", "background", "memory"},
}
FLAGS = {"background", "disable-model-invocation", "user-invocable"}
BUILTINS = frozenset(
    [
        "help",
        "status",
        "clear",
        "compact",
        "config",
        "context",
        "cost",
        "doctor",
        "exit",
        "init",
        "login",
        "logout",
        "memory",
        "model",
        "permissions",
        "resume",
        "review",
        "hooks",
        "agents",
        "mcp",
        "plugin",
        "plugins",
        "skills",
        "color",
        "export",
        "feedback",
        "rename",
        "usage",
        "vim",
    ]
)
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
CALL = re.compile(
    r"\b(?:invoke|call|run|use|continue)\s+(?:the\s+)?(?:skill\s+)?"
    r"(`?/[a-z0-9-]+(?![a-z0-9_/-])`?(?:\s*,?\s*(?:(?:then|and|or)\s+)?`?/[a-z0-9-]+(?![a-z0-9_/-])`?)*)",
    re.IGNORECASE,
)


def valid_type(key: str, value: object) -> bool:
    if key in FLAGS:
        return isinstance(value, bool)
    if key == "maxTurns":
        return type(value) is int and value > 0
    if key == "skills" or (key in {"tools", "disallowedTools", "allowed-tools"} and isinstance(value, list)):
        return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
    return isinstance(value, str) and bool(value.strip())


def definition(path: Path, kind: str, text: str, findings: list[str]) -> tuple[dict[str, object], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        findings.append(f"{path}: yaml frontmatter delimiters required")
        return {}, ""
    end = lines.index("---", 1)
    header = "\n".join(lines[1:end])
    try:
        node = yaml.compose(header, Loader=yaml.SafeLoader)
        if not isinstance(node, yaml.MappingNode) or any(key.tag != "tag:yaml.org,2002:str" for key, _ in node.value):
            findings.append(f"{path}: yaml must be a mapping with string keys")
            return {}, ""
        keys = [key.value for key, _ in node.value]
        if len(set(keys)) != len(keys):
            findings.append(f"{path}: duplicate key in frontmatter")
            return {}, ""
        data = yaml.safe_load(header)
    except (yaml.YAMLError, ValueError, RecursionError, OverflowError):
        findings.append(f"{path}: yaml invalid frontmatter")
        return {}, ""

    for key, value in data.items():
        if key not in FIELDS[kind]:
            findings.append(f"{path}: unknown key {key}")
        elif not valid_type(key, value):
            findings.append(f"{path}: type or empty value for {key}")
    required = {"description"}
    if kind != "command":
        required.add("name")
    if kind == "skill" and re.match(r"^\d\d-", path.parent.name):
        required.update({"model", "disable-model-invocation"})
    for key in sorted(required - data.keys()):
        findings.append(f"{path}: {key} required")
    description = data.get("description")
    if isinstance(description, str) and not 1 <= len(description.strip()) <= 1024:
        findings.append(f"{path}: description must contain 1 to 1024 characters")
    return data, "\n".join(lines[end + 1 :])


def status_compatibility(path: Path, root: Path) -> bool:
    """QE-7 permits the legacy status name only alongside the identical explicit alias."""
    commands = root.parent / "commands"
    alias = commands / "factory-status.md"
    if path != commands / "status.md" or not alias.is_file() or alias.is_symlink() or path.is_symlink():
        return False
    original = path.read_bytes()
    command = b"Run `uv run python .claude/skills/sw-factory/skills/shared/scripts/status.py`."
    return command in original.splitlines() and alias.read_bytes() == original


MENTION = re.compile(r"(?<![\w./-])/([a-zA-Z0-9-]+)(?![\w/-])")


def restricted_mentions(path: Path, body: str, offset: int, disabled: set[str], findings: list[str]) -> None:
    for line, text in enumerate(body.splitlines(), offset + 1):
        for match in MENTION.finditer(text):
            if match[1] in disabled and not text[: match.start()].endswith(("[human-only] ", "[human-only] `")):
                findings.append(f"{path}: invocation prohibited for /{match[1]} (line {line})")


def check_runner_text(root: Path, disabled: set[str], findings: list[str]) -> None:
    scripts = root / "shared/scripts"
    for path in sorted(scripts.glob("*.py")):
        if not path.name.startswith(("afk_", "runner_")):
            continue
        module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        # A ChapterRun command starts a user session. It is not a nested invocation.
        entries = {
            node.args[1]
            for node in ast.walk(module)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "ChapterRun"
            and len(node.args) >= 2
        }
        if module.body and isinstance(module.body[0], ast.Expr) and ast.get_docstring(module):
            entries.add(module.body[0].value)
        for node in ast.walk(module):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node not in entries:
                restricted_mentions(path, node.value, node.lineno - 1, disabled, findings)


def check_definitions(root: Path, findings: list[str]) -> None:
    paths = {
        "skill": root.rglob("SKILL.md"),
        "command": (root.parent / "commands").rglob("*.md"),
        "agent": (root.parent / "agents").rglob("*.md"),
    }
    names: dict[str, dict[str, Path]] = {kind: {} for kind in paths}
    disabled: set[str] = set()
    definitions = []
    for kind, files in paths.items():
        for path in sorted(files):
            text = path.read_text(encoding="utf-8")
            folder = path.parent.name
            if kind == "skill":
                if re.match(r"^\d\d-", folder) and not re.fullmatch(r"0[1-8]-.+", folder):
                    findings.append(f"{path}: folder must start with chapter 01 through 08")
                for phrase in DEPRECATED:
                    if phrase in text:
                        findings.append(f"{path}: contains deprecated policy phrase: {phrase}")
            data, body = definition(path, kind, text, findings)
            names_to_check = [data.get("name", path.stem)] if kind == "command" else [data.get("name")]
            if kind == "command" and path.stem != names_to_check[0]:
                names_to_check.append(path.stem)
            for name in names_to_check:
                if not isinstance(name, str) or len(name) > 64 or not NAME.fullmatch(name):
                    findings.append(f"{path}: name must be a lowercase slug of at most 64 characters")
                    continue
                legacy = kind == "command" and name == "status" and status_compatibility(path, root)
                if kind != "agent" and name in BUILTINS and not legacy:
                    findings.append(f"{path}: built-in command collision /{name}")
                if name in names[kind]:
                    findings.append(f"{path}: duplicate {kind} name {name} also used by {names[kind][name]}")
                names[kind][name] = path
                if kind == "skill" and data.get("disable-model-invocation") is True:
                    disabled.add(name)
            definitions.append((path, kind, data, body, len(text.splitlines()) - len(body.splitlines())))

    for name in sorted(names["skill"].keys() & names["command"].keys()):
        findings.append(f"{names['command'][name]}: duplicate slash name /{name} with {names['skill'][name]}")

    check_runner_text(root, disabled, findings)
    for path, kind, data, body, header_lines in definitions:
        if kind in {"skill", "agent"}:
            restricted_mentions(path, body, header_lines, disabled, findings)
        agent = data.get("agent")
        builtins = {"Explore", "Plan", "general-purpose"}
        if isinstance(agent, str) and agent not in builtins and agent not in names["agent"]:
            findings.append(f"{path}: reference to missing agent {agent}")
        skills = data.get("skills", [])
        if isinstance(skills, list) and valid_type("skills", skills):
            for skill in skills:
                if skill not in names["skill"]:
                    findings.append(f"{path}: reference to missing skill {skill}")
        for match in CALL.finditer(body):
            if re.search(r"\b(?:not|never|do not|don't)\s+$", body[max(0, match.start() - 20) : match.start()], re.I):
                continue
            for target in re.findall(r"/([a-zA-Z0-9-]+)", match[1]):
                if target not in names["skill"] and target not in names["command"] and target not in BUILTINS:
                    findings.append(f"{path}: reference to missing /{target}")
        links = re.findall(r"\]\(([^\s)]+)\)", body)
        links.extend(re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([^\s`)]+)", body))
        for link in sorted(set(links)):
            local = link.split("#")[0]
            if local and not re.match(r"^[a-zA-Z]+:|^\$|^/", local) and not (path.parent / local).exists():
                findings.append(f"{path}: reference to missing file {local}")


def audit(root: Path = SKILLS) -> list[str]:
    findings: list[str] = []
    check_definitions(root, findings)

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
    count = len(list(SKILLS.rglob("SKILL.md")))
    print(f"skill audit passed: {count} skills, policy {POLICY_VERSION}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
