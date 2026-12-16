"""Optional external token optimization tools for the ELIMS factory.

Two third-party tools can cut the context that Claude Code sessions spend on
tool output. Both are off unless a person turns them on, each with its own
switch, and the factory works the same without them:

- ``ELIMS_RTK=1`` turns on RTK (Rust Token Killer). The ``rtk_rewrite.py``
  PreToolUse hook then prefixes a short, reviewed list of read-only commands
  with ``rtk`` so that their output reaches the model in compact form. Every
  other command runs unchanged.
- ``ELIMS_CONTEXT_MODE=1`` turns on the Context Mode MCP server, in Chapter 6
  sessions only and without its hooks. Verifiers can index a large local file
  and search it instead of reading all of it. The tools that run code, fetch
  URLs, or upgrade the server are removed from the session and denied by
  ``guard_mcp.py``.

The reviewed versions and the reasons for every limit are in
``docs/operations/external-token-tools.md``. Change a pin or the command list
only in a pull request that repeats that review and updates the tests.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

# --- Switches -------------------------------------------------------------

RTK_SWITCH = "ELIMS_RTK"
CONTEXT_MODE_SWITCH = "ELIMS_CONTEXT_MODE"
RTK_BINARY_VARIABLE = "ELIMS_RTK_BIN"
CACHE_DIRECTORY = Path(".elims-cache")

# --- RTK ------------------------------------------------------------------

RTK_VERSION = "1.3.0"
RTK_TAG = "v1.3.0"
RTK_COMMIT = "b3693b49c56ce2bf8d6529600a8a586345a6f226"
# Use the ``rtk-oss`` edition: Apache-2.0 only, without the BUSL-1.1 engine.
RTK_SHA256 = {
    "rtk-oss-x86_64-unknown-linux-musl.tar.gz": "e24a74d05cc66fe7e4eaa31421198314bbb68ad434570141808c58ee2bf4035a",
    "rtk-oss-aarch64-unknown-linux-musl.tar.gz": "432098dc93120f5645c6e69c7b2b5bbd50f754fd0139fcac4faa35dcdd71b68e",
    "rtk-oss-x86_64-apple-darwin.tar.gz": "ba587b28643cdb883985b9546a8c919ca115f443c18d423549276f3211ae9fcb",
    "rtk-oss-aarch64-apple-darwin.tar.gz": "a6c8188d84e0f412418748febb2fe9ae819bf79974d7822384b072a7f9de10fc",
    "rtk-oss-x86_64-pc-windows-msvc.zip": "dafffdafcaf7213a5ce125e5d1ffe17207ce93bbb7b69214199b0bef11dc1341",
}

# Commands that RTK may compact. Each entry is the program and the leading
# subcommand words. They only read state, and their compact form was checked
# against the pinned version to keep every error, warning, and finding.
RTK_COMMANDS: tuple[tuple[str, ...], ...] = (
    ("git", "status"),
    ("git", "log"),
    ("git", "branch"),
    ("gh", "pr", "list"),
    ("gh", "pr", "checks"),
    ("gh", "issue", "list"),
    ("gh", "run", "list"),
    ("ruff", "check"),
    ("ruff", "format"),
    ("mypy",),
    ("docker", "ps"),
    ("docker", "compose", "ps"),
)

# Commands that stay raw, with the reason. Tests keep this list honest.
RTK_EXCLUDED: dict[str, str] = {
    "pytest": "rtk 1.3.0 drops the pytest warnings summary when all tests pass",
    "vitest": "rtk rewrites `vitest run` to `rtk vitest` and drops the `run` argument",
    "npm": "rtk rewrites `npm run lint` to `rtk lint`, which runs a different program",
    "npx": "rtk routes npx to its own filters, which can change the program that runs",
    "playwright": "not checked against ELIMS reports; the line reporter is already short",
    "git diff": "reviewers need the complete diff",
    "git show": "reviewers need the complete commit",
    "gh pr view": "pull request bodies hold evidence and must stay complete",
    "gh issue view": "issue bodies hold the specification and must stay complete",
    "gh run view": "CI logs are evidence; save them to a file and read the lines that matter",
    "docker compose logs": "log deduplication can hide the first occurrence of an error",
}

SHELL_SYNTAX = re.compile(r"[|&;<>()$`\\\n\r*?{}\[\]!#~]")
ENVIRONMENT_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*")
RTK_ENVIRONMENT = {"RTK_TELEMETRY_DISABLED": "1"}
RTK_DATA_VARIABLES = {
    "RTK_CONFIG_DIR": "config",
    "RTK_DB_PATH": "history.db",
    "RTK_RECALL_DB": "recall.db",
    "RTK_TEE_DIR": "tee",
}

# --- Context Mode ---------------------------------------------------------

CONTEXT_MODE_VERSION = "2.2.20"
CONTEXT_MODE_COMMIT = "f9dbfa14"
CONTEXT_MODE_INTEGRITY = (
    "sha512-ENI9S0sS5yWfDT733U1pzDF6YGj8k0MKjDIVFiDI2Lxxyk4WxT6pzL/wI4bib3zWDXfm5cHsIo+m4Slz0087zg=="
)
CONTEXT_MODE_SERVER = "context-mode"
CONTEXT_MODE_CHAPTERS = frozenset({"ch06"})
# Tools that keep data on the machine and run no code. Every other tool is
# removed from the session and denied by the MCP guard.
CONTEXT_MODE_ALLOWED = frozenset({"ctx_index", "ctx_search", "ctx_resume", "ctx_stats"})
CONTEXT_MODE_DENIED = frozenset({"ctx_execute", "ctx_batch", "ctx_doctor", "ctx_upgrade", "ctx_purge"})


def enabled(name: str, environ: Mapping[str, str] | None = None) -> bool:
    """Return True only for an explicit opt-in: ``1``, ``true``, ``yes``, or ``on``."""
    value = (environ if environ is not None else os.environ).get(name, "")
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Rewrite:
    """The result of a rewrite check: the new command, or the reason to keep the original."""

    command: str | None
    reason: str


def rtk_binary(environ: Mapping[str, str] | None = None) -> str | None:
    env = environ if environ is not None else os.environ
    configured = env.get(RTK_BINARY_VARIABLE, "").strip()
    if configured:
        return configured if Path(configured).is_file() else None
    return shutil.which("rtk", path=env.get("PATH"))


def rtk_version(binary: str, environ: Mapping[str, str] | None = None) -> str | None:
    env = dict(environ) if environ is not None else None
    try:
        result = subprocess.run(  # noqa: S603
            [binary, "--version"], capture_output=True, text=True, timeout=5, check=False, env=env
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.fullmatch(r"rtk\s+(\S+)", result.stdout.strip())
    return match.group(1) if result.returncode == 0 and match else None


def program_offset(words: Sequence[str]) -> int:
    """Return where the program starts: after a bare ``uv run``, else at the start."""
    return 2 if list(words[:2]) == ["uv", "run"] and len(words) > 2 else 0


def allowed_command(words: Sequence[str]) -> bool:
    rest = list(words[program_offset(words) :])
    if not rest:
        return False
    return any(tuple(rest[: len(entry)]) == entry for entry in RTK_COMMANDS)


def rtk_policy(command: str, root: Path, environ: Mapping[str, str] | None = None) -> Rewrite:
    """Check everything that does not need the RTK binary. Return the words or the reason."""
    env = environ if environ is not None else os.environ
    if not enabled(RTK_SWITCH, env):
        return Rewrite(None, f"{RTK_SWITCH} is not set")
    if env.get("RTK_TRUST_PROJECT_FILTERS") or (root / ".rtk").exists():
        return Rewrite(None, "project-local RTK filters can change output (CVE-2026-45792); RTK stays off")
    if SHELL_SYNTAX.search(command):
        return Rewrite(None, "shell syntax: pipes, redirects, chains, and expansions stay raw")
    try:
        words = shlex.split(command)
    except ValueError:
        return Rewrite(None, "the command cannot be parsed")
    if not words or ENVIRONMENT_ASSIGNMENT.fullmatch(words[0]):
        return Rewrite(None, "a leading variable assignment bypasses RTK")
    if Path(words[0]).name.lower().removesuffix(".exe") == "rtk":
        return Rewrite(None, "the command already runs rtk")
    if not allowed_command(words):
        return Rewrite(None, "the command is not on the reviewed RTK list")
    return Rewrite(command, "allowed")


def rtk_rewrite(
    command: str,
    root: Path,
    environ: Mapping[str, str] | None = None,
    run: subprocess.CompletedProcess[str] | None = None,
) -> Rewrite:
    """Return the RTK form of ``command``, or the reason to run it unchanged.

    The rewrite must only insert one ``rtk`` word before the program. Any other
    change (a different program, a dropped argument) keeps the original.
    """
    env = environ if environ is not None else os.environ
    policy = rtk_policy(command, root, env)
    if policy.command is None:
        return policy
    binary = rtk_binary(env)
    if binary is None:
        return Rewrite(None, "the rtk executable is not installed")
    version = rtk_version(binary, env)
    if version != RTK_VERSION:
        return Rewrite(None, f"rtk {version or 'unknown'} is not the reviewed version {RTK_VERSION}")
    if run is None:
        try:
            run = subprocess.run(  # noqa: S603
                [binary, "rewrite", "--", command],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env={key: value for key, value in env.items() if key != "RTK_REWRITE_HOST"},
            )
        except (OSError, subprocess.SubprocessError):
            return Rewrite(None, "rtk rewrite failed to run")
    if run.returncode not in {0, 3}:
        return Rewrite(None, "rtk has no compact form for the command")
    words = shlex.split(command)
    offset = program_offset(words)
    expected = [*words[:offset], "rtk", *words[offset:]]
    try:
        proposed = shlex.split(run.stdout.strip())
    except ValueError:
        return Rewrite(None, "rtk returned a command that cannot be parsed")
    if proposed != expected:
        return Rewrite(None, "rtk changed more than the program prefix")
    prefix = shlex.join(words[:offset])
    rtk_word = shlex.quote(binary) if env.get(RTK_BINARY_VARIABLE, "").strip() else "rtk"
    rest = command.strip()
    if offset:
        rest = rest.split(None, offset)[offset]
    return Rewrite(f"{prefix} {rtk_word} {rest}".strip(), "rewritten")


def rtk_environment(root: Path) -> dict[str, str]:
    """Return the variables that keep RTK data in the repository cache and telemetry off."""
    base = root / CACHE_DIRECTORY / "rtk"
    values = dict(RTK_ENVIRONMENT)
    values |= {name: str(base / leaf) for name, leaf in RTK_DATA_VARIABLES.items()}
    return values


def context_mode_data_dir(root: Path) -> Path:
    return root / CACHE_DIRECTORY / "context-mode"


def context_mode_server(data_dir: Path) -> dict[str, object]:
    """Return the MCP server entry for the pinned Context Mode, without its hooks."""
    return {
        "command": "npx",
        "args": ["-y", "--ignore-scripts", f"context-mode@{CONTEXT_MODE_VERSION}", "server", "--agent", "claude-code"],
        "env": {"CONTEXT_MODE_DATA_DIR": str(data_dir)},
    }


def context_mode_tool(name: str) -> str:
    return f"mcp__{CONTEXT_MODE_SERVER}__{name}"


def session_options(chapter: str, root: Path, log_dir: Path, environ: Mapping[str, str] | None = None) -> list[str]:
    """Return extra ``claude`` arguments for one runner session.

    Empty unless ``ELIMS_CONTEXT_MODE`` is on and the chapter may use Context
    Mode. The caller keeps ``--strict-mcp-config``, so no other server starts.
    """
    env = environ if environ is not None else os.environ
    if not enabled(CONTEXT_MODE_SWITCH, env) or chapter not in CONTEXT_MODE_CHAPTERS:
        return []
    log_dir.mkdir(parents=True, exist_ok=True)
    config = log_dir / f"{chapter}-context-mode.mcp.json"
    server = context_mode_server(context_mode_data_dir(root) / chapter)
    config.write_text(json.dumps({"mcpServers": {CONTEXT_MODE_SERVER: server}}, indent=2) + "\n", encoding="utf-8")
    denied = ",".join(context_mode_tool(name) for name in sorted(CONTEXT_MODE_DENIED))
    return ["--mcp-config", str(config), "--disallowedTools", denied]


def session_environment(root: Path, environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return the variables to add to a runner session for the tools that are on."""
    env = environ if environ is not None else os.environ
    return rtk_environment(root) if enabled(RTK_SWITCH, env) else {}


def status(root: Path, environ: Mapping[str, str] | None = None) -> dict[str, object]:
    """Report each tool: switch, executable, version, and whether it is active."""
    env = environ if environ is not None else os.environ
    binary = rtk_binary(env)
    version = rtk_version(binary, env) if binary else None
    rtk_on = enabled(RTK_SWITCH, env)
    npx = shutil.which("npx", path=env.get("PATH"))
    return {
        "rtk": {
            "enabled": rtk_on,
            "binary": binary,
            "version": version,
            "reviewed_version": RTK_VERSION,
            "active": rtk_on and version == RTK_VERSION and not (root / ".rtk").exists(),
        },
        "context_mode": {
            "enabled": enabled(CONTEXT_MODE_SWITCH, env),
            "npx": npx,
            "reviewed_version": CONTEXT_MODE_VERSION,
            "chapters": sorted(CONTEXT_MODE_CHAPTERS),
            "data_dir": str(context_mode_data_dir(root)),
        },
    }


def labels(environ: Mapping[str, str] | None = None) -> dict[str, object]:
    """Return the benchmark label of a run: which tools were on, and their versions."""
    env = environ if environ is not None else os.environ
    return {
        "rtk": RTK_VERSION if enabled(RTK_SWITCH, env) else None,
        "context_mode": CONTEXT_MODE_VERSION if enabled(CONTEXT_MODE_SWITCH, env) else None,
    }


def clean(root: Path) -> list[str]:
    """Delete the local data of both tools. Return the removed paths."""
    removed: list[str] = []
    for path in (root / CACHE_DIRECTORY / "rtk", context_mode_data_dir(root)):
        if path.exists():
            shutil.rmtree(path)
            removed.append(str(path))
    return removed


def settings_snippet(root: Path) -> dict[str, object]:
    """Return the ``env`` block for ``.claude/settings.local.json`` that turns RTK on for one person."""
    return {"env": {RTK_SWITCH: "1", **rtk_environment(root)}}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect and clean the optional external token tools.")
    parser.add_argument("action", choices=["status", "settings", "check", "mcp-config", "clean"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--command", help="with check: the shell command to test against the RTK policy")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.action == "status":
        print(json.dumps(status(root), indent=2))
    elif args.action == "settings":
        print(json.dumps(settings_snippet(root), indent=2))
    elif args.action == "mcp-config":
        options = session_options("ch06", root, root / CACHE_DIRECTORY / "context-mode", {CONTEXT_MODE_SWITCH: "1"})
        print(json.dumps({"claude_arguments": options}, indent=2))
    elif args.action == "check":
        result = rtk_rewrite(args.command or "", root)
        print(json.dumps({"command": args.command, "rewrite": result.command, "reason": result.reason}, indent=2))
    else:
        print(json.dumps({"removed": clean(root)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
