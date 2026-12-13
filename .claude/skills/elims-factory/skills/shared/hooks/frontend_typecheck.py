"""Stop hook that type-checks the frontend when Claude changed TypeScript files.

Biome formats and lints each file on edit, but it does not check types across
files. When Claude finishes a response and the working tree has changed
``.ts`` or ``.tsx`` files under ``frontend/``, this hook runs ``tsc -b`` (the
type-check half of ``npm run build``). Type errors go back to Claude (exit
code 2) so it fixes them before it stops.

The hook runs at most once for each state of the changed files, and never for a
response that a Stop hook already continued, so it cannot loop. It does nothing
when ``frontend/node_modules`` has no TypeScript install.

Adapted from the ``stop:format-typecheck`` hook of everything-claude-code (MIT).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SUFFIXES = (".ts", ".tsx", ".mts", ".cts")
TSC_SCRIPT = Path("node_modules", "typescript", "bin", "tsc")
MAX_LINES = 40


def changed_typescript(root: Path) -> list[Path]:
    """Return changed, untracked, or staged TypeScript files under frontend/."""
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all", "--", "frontend"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            cwd=root,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    files = []
    for line in result.stdout.splitlines():
        name = line[3:].split(" -> ")[-1].strip('"')
        path = root / name
        if name.endswith(SUFFIXES) and "node_modules/" not in name and path.is_file():
            files.append(path)
    return sorted(files)


def fingerprint(files: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def state_file(root: Path, session: str) -> Path:
    key = hashlib.sha256(f"{root}:{session}".encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"elims-tsc-{key}"


def tsc_command(frontend: Path) -> list[str] | None:
    script = frontend / TSC_SCRIPT
    node = shutil.which("node")
    if node is None or not script.is_file():
        return None
    return [node, str(script), "-b", "--pretty", "false"]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict) or payload.get("stop_hook_active"):
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()).resolve()
    frontend = root / "frontend"
    command = tsc_command(frontend)
    files = changed_typescript(root)
    if command is None or not files:
        return 0
    state = state_file(root, str(payload.get("session_id", "")))
    current = fingerprint(files)
    if state.is_file() and state.read_text(encoding="utf-8") == current:
        return 0
    state.write_text(current, encoding="utf-8")
    try:
        result = subprocess.run(  # noqa: S603 - fixed tsc command
            command, capture_output=True, text=True, timeout=150, check=False, cwd=frontend
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    if result.returncode == 0:
        return 0
    lines = (result.stdout + result.stderr).strip().splitlines()
    shown = "\n".join(lines[:MAX_LINES])
    more = f"\n... {len(lines) - MAX_LINES} more lines" if len(lines) > MAX_LINES else ""
    print(f"tsc -b reports type errors in frontend/. Fix them before you finish:\n{shown}{more}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
