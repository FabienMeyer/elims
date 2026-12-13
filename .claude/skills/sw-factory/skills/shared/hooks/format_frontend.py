"""PostToolUse hook that formats and lints each frontend file Claude edits.

Claude Code runs this hook after Edit, MultiEdit, and Write. For a file under
``frontend/`` that Biome handles, it runs ``biome check --write`` with the
frontend configuration, which formats the file and applies safe lint fixes.
Remaining Biome errors go back to Claude (exit code 2) so it fixes them before
the CI lint job sees them.

The hook does nothing when ``frontend/node_modules`` has no Biome install, so a
checkout without ``npm ci`` keeps working.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SUFFIXES = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".jsonc", ".css"})
# Biome ignores these folders through biome.json; skipping them here avoids a process start.
SKIPPED_PARTS = frozenset({"node_modules", "dist", "site", "coverage", "playwright-report", "test-results"})
BIOME_SCRIPT = Path("node_modules", "@biomejs", "biome", "bin", "biome")


def target_file(payload: dict[str, object], root: Path) -> Path | None:
    tool_input = payload.get("tool_input")
    raw = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(raw, str):
        return None
    path = Path(raw).resolve()
    frontend = (root / "frontend").resolve()
    if path.suffix not in SUFFIXES or not path.is_file() or not path.is_relative_to(frontend):
        return None
    if SKIPPED_PARTS.intersection(path.relative_to(frontend).parts):
        return None
    return path


def biome_command(frontend: Path) -> list[str] | None:
    script = frontend / BIOME_SCRIPT
    node = shutil.which("node")
    if node is None or not script.is_file():
        return None
    return [node, str(script)]


def biome(command: list[str], args: list[str], frontend: Path) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(  # noqa: S603 - fixed Biome command on a repository file
            [*command, *args], capture_output=True, text=True, timeout=60, check=False, cwd=frontend
        )
    except (OSError, subprocess.SubprocessError):
        return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()).resolve()
    path = target_file(payload if isinstance(payload, dict) else {}, root)
    if path is None:
        return 0
    frontend = (root / "frontend").resolve()
    command = biome_command(frontend)
    if command is None:
        return 0
    relative = path.relative_to(frontend).as_posix()
    flags = ["--no-errors-on-unmatched", "--colors=off"]
    biome(command, ["check", "--write", *flags, relative], frontend)
    result = biome(command, ["check", *flags, relative], frontend)
    if result is None or result.returncode == 0:
        return 0
    report = (result.stdout + result.stderr).strip()
    print(f"biome still reports issues in frontend/{relative}. Fix them:\n{report}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
