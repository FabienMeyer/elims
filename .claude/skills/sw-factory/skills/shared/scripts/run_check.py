"""Run one check command and give the agent a compact, structured result.

Every command output stays in a Claude Code session and each later turn reads
it again. This wrapper keeps the complete output on disk as evidence and prints
only a short JSON result: the exit code, test counts, and the failure lines that
matter. It replaces the "pipe through tail" advice, which can cut away the very
failure that the agent needs.

    uv run python .claude/skills/sw-factory/skills/shared/scripts/run_check.py \\
        --name backend-tests -- uv run pytest -q --tb=short backend/tests

Behavior
--------
* The wrapper exits with the command's exit code (124 after a timeout, 127 when
  the command is not found), so a gate that reads the exit code still works.
* The complete stdout and stderr go to ``<log-dir>/<name>-<time>.log`` with
  known secret formats and the values of secret-named environment variables
  replaced by ``[REDACTED]``. The result names the log and its SHA-256 digest.
* Failures are extracted by pattern (pytest, Vitest, Playwright, ruff, mypy,
  TypeScript, and generic error and traceback lines with context), not by
  keeping the last lines. When nothing matches, the result has the tail.
* ``--timeout`` stops the command and its child processes on Linux, macOS, and
  Windows.
* ``--reuse`` returns an earlier *passing* result when the content-addressed key
  is unchanged: the exact command, the working directory, the content of every
  input file, the dependency lockfiles, the Python version and platform, and the
  values of the ``--env`` variables. Reuse is off unless asked for, and
  ``ELIMS_CHECK_REUSE=off`` (set by the AFK runner for Chapter 6 and 8 sessions)
  disables it, so verification and acceptance evidence is always fresh.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

TIMEOUT_EXIT = 124
NOT_FOUND_EXIT = 127
MAX_FAILURE_LINES = 60
TAIL_LINES = 20
CONTEXT = 3
LOCKFILES = ("uv.lock", "frontend/package-lock.json", "pyproject.toml", "frontend/package.json")
REDACTED = "[REDACTED]"
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|CREDENTIAL", re.IGNORECASE)
SECRET_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(authorization:\s*bearer\s+)[^\s\"']+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
)
# Test failures come first, then other specific formats; generic words only fill the budget left.
TEST_FAILURE = re.compile(
    r"^FAILED\s|^ERROR\s+\S+::|"  # pytest summary lines
    r"^E\s{2,}|"  # pytest assertion detail
    r"^_{3,} .+ _{3,}$|"  # pytest failure header
    r"^\s*(FAIL|\u00d7|\u2717|\u2718)\s"  # Vitest and Playwright failures
)
STRONG_FAILURE = re.compile(
    r"^(FAILED|ERROR)\s|"  # pytest summary lines
    r"^E\s{2,}|"  # pytest assertion detail
    r"^_{3,} .+ _{3,}$|"  # pytest failure header
    r"^\s*(FAIL|\u00d7|\u2717|\u2718)\s|"  # Vitest and Playwright failures
    r"^\S+:\d+(:\d+)?:? (error|[A-Z]{1,4}\d{2,4})\b|"  # mypy, ruff, compilers
    r"\berror TS\d+|"  # TypeScript
    r"^Traceback \(most recent call last\)|"
    r"^\w*(Error|Exception)(:|$)"
)
WEAK_FAILURE = re.compile(r"\b(error|failed|failure|fatal)\b", re.IGNORECASE)
SUMMARY = re.compile(r"\b\d+ (failed|errors?|passed)\b|^Tests\s+\d+|^=+ .*(failed|error).* =+$", re.IGNORECASE)
PYTEST_COUNTS = re.compile(r"(?:^|\s)(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)\b")
VITEST_COUNTS = re.compile(r"Tests\s+(?:(\d+) failed \| )?(\d+) passed")


def redact(text: str, env: Mapping[str, str] | None = None) -> str:
    """Replace secret values and known token formats."""
    env = os.environ if env is None else env
    for name, value in env.items():
        if SECRET_NAME.search(name) and len(value) >= 8:
            text = text.replace(value, REDACTED)
    for pattern in SECRET_PATTERNS:
        text = pattern.sub(lambda m: (m.group(1) if m.lastindex else "") + REDACTED, text)
    return text


def _window(index: int, size: int) -> range:
    return range(max(0, index - CONTEXT), min(size, index + CONTEXT + 1))


def extract_failures(lines: Sequence[str], limit: int = MAX_FAILURE_LINES) -> list[str]:
    """Return the failure lines with a little context, in log order, within ``limit`` lines.

    The final summary lines are always kept. Specific failure formats are kept before generic
    lines that only contain a word such as "error", so captured log noise cannot push out the
    failure that matters.
    """
    size = len(lines)
    summary = [i for i in range(size) if SUMMARY.search(lines[i])][-3:]
    tests = [i for i in range(size) if TEST_FAILURE.search(lines[i])]
    seen = set(tests)
    strong = [i for i in range(size) if i not in seen and STRONG_FAILURE.search(lines[i])]
    seen |= set(strong)
    weak = [i for i in range(size) if i not in seen and WEAK_FAILURE.search(lines[i])]
    if not (summary or tests or strong or weak):
        return []
    keep: set[int] = set(summary)
    for group in (tests, strong, weak):
        for index in group:
            window = set(_window(index, size)) | {index}
            if len(keep | window) > limit:
                window = {index}
            if len(keep | window) <= limit:
                keep |= window
    candidates = set(summary) | {j for i in tests + strong + weak for j in _window(i, size)}
    selected: list[str] = []
    previous = -2
    for index in sorted(keep):
        if index != previous + 1 and selected:
            selected.append("...")
        selected.append(lines[index])
        previous = index
    left = len(candidates - keep)
    if left:
        selected.append(f"... ({left} more matching lines in the log)")
    return selected


def test_counts(text: str) -> dict[str, int]:
    """Return the test counts of a pytest or Vitest summary, when the output has one."""
    counts = {
        ("error" if kind.startswith("error") else kind): int(number) for number, kind in PYTEST_COUNTS.findall(text)
    }
    match = VITEST_COUNTS.search(text)
    if not counts and match:
        counts = {"failed": int(match.group(1) or 0), "passed": int(match.group(2))}
    return counts


class ReuseUnavailable(RuntimeError):
    """The input files cannot be listed reliably, so a reuse key would be unsafe."""


def files_of(root: Path, inputs: Iterable[str]) -> list[Path]:
    """Tracked and untracked (not ignored) files under the inputs, or under ``root`` without inputs."""
    command = ["git", "ls-files", "-co", "--exclude-standard", "--", *inputs]
    listed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)  # noqa: S603
    if listed.returncode != 0:
        raise ReuseUnavailable(f"cannot list the input files with git: {listed.stderr.strip()}")
    return sorted(root / line for line in listed.stdout.splitlines() if (root / line).is_file())


def cache_key(root: Path, command: Sequence[str], inputs: Sequence[str], env_names: Sequence[str]) -> str:
    digest = hashlib.sha256()
    cwd = Path.cwd().resolve()
    where = cwd.relative_to(root.resolve()).as_posix() if cwd.is_relative_to(root.resolve()) else str(cwd)
    digest.update(json.dumps({"command": list(command), "cwd": where}).encode())
    digest.update(f"{sys.version}|{platform.platform()}".encode())
    for name in sorted(env_names):
        digest.update(f"{name}={os.environ.get(name, '')}".encode())
    paths = files_of(root, inputs) + [root / name for name in LOCKFILES if (root / name).is_file()]
    for path in sorted(set(paths)):
        digest.update(str(path.relative_to(root)).replace("\\", "/").encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def reuse_allowed(requested: bool, env: Mapping[str, str] | None = None) -> bool:
    env = os.environ if env is None else env
    return requested and env.get("ELIMS_CHECK_REUSE", "").lower() not in {"off", "0", "false", "no"}


def _stop(process: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False)  # noqa: S603, S607
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.kill()


def execute(command: Sequence[str], timeout: float | None) -> tuple[int, str, bool]:
    """Run the command; return its exit code, its decoded output, and whether it timed out."""
    binary = shutil.which(command[0])
    if binary is None:
        return NOT_FOUND_EXIT, f"command not found: {command[0]}\n", False
    options: dict[str, Any] = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    else:
        options["start_new_session"] = True
    process = subprocess.Popen([binary, *command[1:]], **options)  # noqa: S603
    try:
        output, _ = process.communicate(timeout=timeout)
        return process.returncode, output.decode("utf-8", errors="replace"), False
    except subprocess.TimeoutExpired:
        _stop(process)
        output, _ = process.communicate()
        return TIMEOUT_EXIT, output.decode("utf-8", errors="replace"), True


def run(
    command: Sequence[str],
    *,
    name: str,
    log_dir: Path,
    root: Path,
    timeout: float | None = None,
    reuse: bool = False,
    inputs: Sequence[str] = (),
    env_names: Sequence[str] = (),
) -> dict[str, Any]:
    log_dir = log_dir if log_dir.is_absolute() else root / log_dir
    try:
        key = cache_key(root, command, inputs, env_names) if reuse_allowed(reuse) else None
    except ReuseUnavailable:
        # Without a reliable file list the key could miss a change: run the check instead.
        key = None
    cache = log_dir / "cache" / f"{key}.json" if key else None
    if cache and cache.is_file():
        saved: dict[str, Any] = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("exit_code") == 0 and Path(saved.get("log", "")).is_file():
            return saved | {"reused": True}
    started = time.monotonic()
    exit_code, output, timed_out = execute(command, timeout)
    duration = round(time.monotonic() - started, 1)
    text = redact(output)
    log_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", name).strip("-") or "check"
    log = log_dir / f"{safe}-{time.strftime('%Y%m%dT%H%M%S')}-{os.getpid()}.log"
    log.write_text(f"$ {redact(' '.join(command))}\n{text}\n[exit {exit_code}]\n", encoding="utf-8")
    lines = text.splitlines()
    status = "timeout" if timed_out else ("passed" if exit_code == 0 else "failed")
    result: dict[str, Any] = {
        "name": name,
        "command": redact(" ".join(command)),
        "status": status,
        "exit_code": exit_code,
        "duration_s": duration,
        "log": str(log),
        "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
        "output_lines": len(lines),
        "counts": test_counts(text),
        "reused": False,
    }
    if status != "passed":
        failures = extract_failures(lines)
        result["failures" if failures else "tail"] = failures or lines[-TAIL_LINES:]
    if key:
        result["cache_key"] = key
    if cache and exit_code == 0:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="check")
    parser.add_argument("--timeout", type=float, default=1800.0, help="seconds (default 1800)")
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/checks"))
    parser.add_argument("--root", type=Path, default=None, help="repository root (default: git top level)")
    parser.add_argument("--reuse", action="store_true", help="return an earlier passing result for the same inputs")
    parser.add_argument("--inputs", nargs="*", default=[], help="paths whose content the result depends on")
    parser.add_argument("--env", nargs="*", default=[], dest="env_names", help="environment variables in the key")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("give the command after --")
    root = args.root
    if root is None:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)  # noqa: S607
        root = Path(top.stdout.strip()) if top.returncode == 0 else Path.cwd()
    result = run(
        command,
        name=args.name,
        log_dir=args.log_dir,
        root=root,
        timeout=args.timeout,
        reuse=args.reuse,
        inputs=args.inputs,
        env_names=args.env_names,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
