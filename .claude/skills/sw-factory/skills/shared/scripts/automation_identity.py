"""Verify the selected principal and user-owned Project before trusted publication."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

QUERY = """query($owner:String!, $number:Int!) {
  viewer { login }
  user(login:$owner) { projectV2(number:$number) { number viewerCanUpdate } }
}"""


def verify(env: Mapping[str, str], response: dict[str, Any], scopes: str) -> str:
    """Return only a validated login. An App denial never selects a different credential."""
    mode = env.get("ELIMS_AUTOMATION_MODE")
    owners = {name.casefold() for name in re.split(r"[,\s]+", env.get("ELIMS_GATE_OWNERS", "")) if name}
    expected = env.get("ELIMS_EXPECTED_LOGIN", "").casefold()
    if not owners or not env.get("GH_TOKEN") or not re.fullmatch(r"[a-z0-9-]+(?:\[bot\])?", expected):
        raise ValueError("incomplete identity configuration")
    owners.update([env["PROJECT_OWNER"].casefold(), env["GITHUB_REPOSITORY"].split("/")[0].casefold()])
    if expected in owners or expected == "github-actions[bot]":
        raise ValueError("an owner or the default workflow identity cannot publish")
    if mode == "app":
        if expected != env.get("APP_SLUG", "").casefold() + "[bot]" or scopes.strip():
            raise ValueError("unexpected application identity")
    elif mode == "bot":
        if expected.endswith("[bot]") or {s.strip() for s in scopes.split(",")} != {"repo", "project"}:
            raise ValueError("the dedicated bot needs only repo and project")
    else:
        raise ValueError("select the app or bot identity explicitly")
    if response.get("errors") or not isinstance(response.get("data"), dict):
        raise ValueError("Project query failed")
    data = response["data"]
    if (data.get("viewer") or {}).get("login", "").casefold() != expected:
        raise ValueError("unexpected GitHub viewer")
    project = (data.get("user") or {}).get("projectV2") or {}
    if project.get("number") != int(env["PROJECT_NUMBER"]) or project.get("viewerCanUpdate") is not True:
        raise ValueError("Project write access not confirmed")
    return expected


def probe(env: Mapping[str, str]) -> str:
    command = [
        "gh",
        "api",
        "--hostname",
        "github.com",
        "--include",
        "graphql",
        "-f",
        f"query={QUERY}",
        "-f",
        f"owner={env['PROJECT_OWNER']}",
        "-F",
        f"number={int(env['PROJECT_NUMBER'])}",
    ]
    raw = subprocess.run(command, capture_output=True, check=True, text=True, timeout=30).stdout  # noqa: S603
    headers, separator, body = raw.partition("\n\n")
    if not separator:
        raise ValueError("missing GitHub response headers")
    scopes = ",".join(
        line.partition(":")[2] for line in headers.splitlines() if line.casefold().startswith("x-oauth-scopes:")
    )
    return verify(env, json.loads(body), scopes)


def main() -> int:
    mode = os.environ.get("ELIMS_AUTOMATION_MODE")
    try:
        login = probe(os.environ)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        reason = "Identity or Project preflight failed. No publication attempted."
        if mode == "app":
            reason += " If the App cannot reach the user Project, configure the dedicated bot and retry explicitly."
        print(reason, file=sys.stderr)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
            summary.write(reason + "\n")
        return 1
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as output:
        output.write(f"ELIMS_AUTOMATION_LOGIN={login}\n")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        source = "App" if mode == "app" else "Dedicated bot fallback"
        summary.write(f"{source} verified as `{login}`. Project update permission confirmed.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
