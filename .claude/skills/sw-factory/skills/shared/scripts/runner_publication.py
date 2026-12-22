"""Project transitions and journaled publication operations without the session client."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import redact
from run_manifest import RunManifest

SCRIPTS = Path(__file__).resolve().parent
SKILLS = SCRIPTS.parents[1]
GITHUB_PR = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_pr.py"
GITHUB_PROJECT = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"

TRANSITIONS = {
    "ch05": ("Technical verification",),
    "ch06": ("Agent system validation", "Technical documentation"),
    "ch07": ("Human acceptance",),
    "automatic": ("Ready to merge",),
}


def resume_status(completed: set[str]) -> str:
    for key in ("ch07", "ch06", "ch05"):
        if key in completed:
            return TRANSITIONS[key][-1]
    return "Ready to implement"


class StopDetails(Protocol):
    """Read-only fields needed to format a stop note."""

    @property
    def returncode(self) -> int: ...

    @property
    def subtype(self) -> str: ...

    @property
    def turns(self) -> int | None: ...

    @property
    def detail(self) -> str: ...


@dataclass
class PublicationRunner:
    root: Path
    publish: bool
    dry_run: bool
    log_dir: Path
    log: list[str] = field(default_factory=list)
    execute: Callable[[list[str], Path], subprocess.CompletedProcess[str]] | None = None
    manifest: RunManifest | None = None
    metrics: list[dict[str, Any]] = field(default_factory=list)
    last_session: StopDetails | None = None
    last_stderr: str = ""
    last_returncode: int = 0

    def run(
        self,
        command: list[str],
        *,
        mutation: bool = False,
        mutation_key: str | None = None,
        check: bool = True,
    ) -> str:
        shown = redact.text(" ".join(command))
        if mutation_key and self.manifest and self.manifest.operation_completed(mutation_key):
            self.log.append(redact.text(f"resumed: {mutation_key} already completed"))
            return ""
        if self.dry_run or (mutation and not self.publish):
            self.log.append(f"planned: {shown}")
            return ""
        # Keep operational inputs (paths, refs and prompts) intact. Only these arguments are public text.
        if mutation:
            command = [
                redact.text(arg) if i and command[i - 1] in {"--body", "--title", "--comment"} else arg
                for i, arg in enumerate(command)
            ]
        if self.execute:
            result = self.execute(command, self.root)
        else:
            # Only the runner writes step summaries and the upload approval.
            env = {k: v for k, v in os.environ.items() if k not in {"GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"}}
            result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, text=True, check=False)  # noqa: S603
        self.last_stderr = redact.text(result.stderr or "")
        self.last_returncode = result.returncode
        self.log.append(f"ran: {shown} -> {result.returncode}")
        if check and result.returncode != 0:
            raise RuntimeError(f"{shown} failed: {self.last_stderr.strip() or redact.text(result.stdout.strip())}")
        if result.returncode == 0 and mutation_key and self.manifest:
            self.manifest.complete_operation(mutation_key)
        return result.stdout

    def status(self, leaf: dict[str, Any], owner: str, project: int, from_status: str, to: str) -> None:
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        command += ["--url", leaf["url"], "--to", to, "--from-status", from_status, "--apply"]
        self.run(command, mutation=True, mutation_key=f"status:{from_status}->{to}")

    def project_status(self, leaf: dict[str, Any], owner: str, project: int) -> str | None:
        """Read the leaf's current Project status (``None`` in a dry or unpublished run)."""
        if self.dry_run or not self.publish:
            return None
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        output = self.run([*command, "--url", leaf["url"]], check=False)
        try:
            return str(json.loads(output).get("current") or "") or None
        except (json.JSONDecodeError, AttributeError):
            return None

    def commit(self, message: str) -> None:
        message = redact.text(message)
        if self.dry_run:
            self.log.append(f"planned: commit '{message}'")
            return
        if not self.publish:
            return
        if self.run(["git", "status", "--porcelain"]).strip():
            self.run(["git", "add", "-A"])
            self.run(["git", "commit", "-m", message])

    def note(self, leaf: dict[str, Any], repo: str, outcome: str, kind: str, limitations: Sequence[str] = ()) -> None:
        """Comment on the leaf: the outcome, the reason, the run, and a note for ``flow.py retry``."""
        session = self.last_session
        run_url = ""
        if os.environ.get("GITHUB_RUN_ID"):
            server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
            run_url = f"{server}/{os.environ.get('GITHUB_REPOSITORY', repo)}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        data = {
            "class": kind,
            "outcome": outcome,
            "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "run": run_url,
        }
        next_step = {
            "transient": "The scheduler starts the delivery again after the wait time, within the retry budget.",
            "max-turns": "The chapter used all its turns. Split the leaf or raise --max-turns, then re-run.",
            "escalated": "The verified work is saved on the leaf branch. To accept exactly these limitations, run "
            f"`/accept-limitations {leaf['issue']} <reason>`, then re-run the delivery: it continues at Chapter 7. "
            "To reject them, delete the leaf branch, fix the cause, and re-run from Chapter 5.",
        }.get(kind, "Read the chapter report in the run artifact, fix the cause, then re-run the delivery.")
        lines = [f"**ELIMS delivery stopped: `{outcome}`**", ""]
        if session is not None:
            lines.append(
                f"- Session: exit `{session.returncode}`, `{session.subtype or 'no result'}`, "
                f"turns `{session.turns if session.turns is not None else '-'}`"
            )
            if session.detail:
                lines.append(f"- Reason: {redact.text(session.detail)[:400]}")
        if run_url:
            lines.append(f"- Run: {run_url}")
        if limitations:
            # An agent wrote this text: keep it on one line and unable to open a comment marker.
            shown = [" ".join(redact.text(item).split()).replace("<!--", "&lt;!--") for item in limitations]
            lines += ["- Limitations that need your decision:", *(f"  - {item}" for item in shown)]
        lines += [f"- Next: {next_step}", "", f"<!-- elims-delivery: {json.dumps(redact.data(data))} -->"]
        body = self.log_dir / "stop-note.md"
        if not self.dry_run:
            body.parent.mkdir(parents=True, exist_ok=True)
            body.write_text(redact.text("\n".join(lines) + "\n"), encoding="utf-8")
        comment = ["gh", "issue", "comment", str(leaf["issue"]), "--repo", repo, "--body-file", str(body)]
        self.run(comment, mutation=True, check=False)
