"""Qualify an installed Claude Code client without starting a model session."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

POLICY = Path(__file__).with_suffix(".json")
FLAGS = {
    "--permission-mode",
    # --max-turns is sent at runtime but omitted from some client help screens.
    "--plugin-dir",
    "--settings",
    "--setting-sources",
    "--strict-mcp-config",
    "--mcp-config",
    "--output-format",
    "--verbose",
    "--model",
    "--print",
}


def version(value: str) -> tuple[int, ...]:
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", value
    ):
        raise ValueError("Expected an exact stable Claude Code version")
    return tuple(map(int, value.split(".")))


def validate(output: str, help_text: str, minimum: str) -> str:
    client = output.strip().removesuffix(" (Claude Code)")
    if version(client) < version(minimum):
        raise ValueError("Claude Code is below the minimum")
    if not FLAGS.issubset(re.findall(r"--[a-z-]+", help_text)):
        raise ValueError("Claude Code lacks required session options")
    return client


def probe(binary: str, minimum: str) -> str:
    env = {key: os.environ[key] for key in ("PATH", "HOME", "SystemRoot") if key in os.environ}
    env["DISABLE_AUTOUPDATER"] = "1"
    with tempfile.TemporaryDirectory() as cwd:

        def read(option: str) -> str:
            return subprocess.check_output([binary, option], cwd=cwd, env=env, text=True, timeout=20)  # noqa: S603

        return validate(read("--version"), read("--help"), minimum)


def change(path: Path, action: str) -> None:
    policy = json.loads(path.read_text())
    current = policy["reference"]
    if action == "promote":
        candidate = probe("claude", policy["minimum"])
        if current and version(candidate) <= version(current):
            raise ValueError("Promotion requires a newer client")
        policy.update(candidate=candidate, reference=candidate, previous=current)
    elif action == "rollback":
        previous = policy["previous"]
        if version(previous) < version(policy["minimum"]):
            raise ValueError("Rollback below minimum")
        policy.update(reference=previous, previous=None)
    else:
        raise ValueError("Unknown action")
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        json.dump(policy, out, indent=2)
        out.write("\n")
    Path(out.name).replace(path)


def install(path: Path) -> str:
    policy = json.loads(path.read_text())
    if not policy["reference"]:
        raise ValueError("Qualify a reference client before enabling autonomous jobs")
    for target in (policy["reference"], policy["previous"]):
        if not target or version(target) < version(policy["minimum"]):
            continue
        try:
            subprocess.run(  # noqa: S603 - exact numeric version checked above
                ["npm", "install", "--global", f"@anthropic-ai/claude-code@{target}"],  # noqa: S607 - trusted setup-node executable
                check=True,
                timeout=180,
            )
            if probe("claude", policy["minimum"]) == target:
                return target
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    raise ValueError("No qualified Claude Code client available")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["promote", "rollback", "install", "check"])
    action = parser.parse_args().action
    if action == "install":
        selected = install(POLICY)
        print(f"Selected Claude Code {selected}")
        if os.environ.get("GITHUB_ENV"):
            with Path(os.environ["GITHUB_ENV"]).open("a") as out:
                out.write(f"ELIMS_SESSION_VERSION={selected}\nDISABLE_AUTOUPDATER=1\n")
    elif action == "check":
        print(probe("claude", json.loads(POLICY.read_text())["minimum"]))
    else:
        change(POLICY, action)


if __name__ == "__main__":
    main()
