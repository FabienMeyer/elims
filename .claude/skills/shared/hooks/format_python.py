"""PostToolUse hook that formats and lints each Python file Claude edits.

Claude Code runs this hook after Edit, MultiEdit, and Write. For a ``.py`` file
inside the repository, it runs ``ruff format`` and ``ruff check --fix`` with
the repository configuration. Remaining lint findings go back to Claude
(exit code 2) so it fixes them before the CI lint job sees them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RUFF = ["uv", "run", "--quiet", "ruff"]


def target_file(payload: dict[str, object], root: Path) -> Path | None:
    tool_input = payload.get("tool_input")
    raw = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(raw, str) or not raw.endswith(".py"):
        return None
    path = Path(raw).resolve()
    if not path.is_file() or not path.is_relative_to(root):
        return None
    return path


def ruff(args: list[str], root: Path) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(  # noqa: S603 - fixed ruff command on a repository file
            [*RUFF, *args], capture_output=True, text=True, timeout=60, check=False, cwd=root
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
    relative = str(path.relative_to(root))
    ruff(["format", relative], root)
    ruff(["check", "--fix", "--quiet", relative], root)
    result = ruff(["check", "--quiet", "--output-format", "concise", relative], root)
    if result is None or result.returncode == 0:
        return 0
    print(f"ruff still reports issues in {relative}. Fix them:\n{result.stdout.strip()}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
