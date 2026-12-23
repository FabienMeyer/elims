"""Headless chapter sessions, output capture, metrics and result classification."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import claude_runtime  # noqa: E402
import external_tools  # noqa: E402
import redact  # noqa: E402
import usage_metrics  # noqa: E402
from run_manifest import session_manifest  # noqa: E402
from runner_gates import ChapterRun, parse_verdict  # noqa: E402
from runner_publication import (  # noqa: E402
    PAYLOAD,
    SESSION_STOPS,
    PublicationRunner,
    handoff_git,
    inspect_chapter,
    quarantine,
)
from session_stream import redact_stream  # noqa: E402
from workflow_policy import POLICY_VERSION  # noqa: E402

SKILLS = SCRIPTS.parents[1]
PLUGIN_DIR = Path(".claude", "skills", "sw-factory")


def chapter_model(key: str, default: str | None) -> str | None:
    """Return the model of a chapter: ELIMS_AFK_MODEL_<KEY>, else the run default, else Claude Code's."""
    return os.environ.get(f"ELIMS_AFK_MODEL_{key.upper()}") or default or None


# The reviewer whose repeated invocation marks a correction round in each chapter.
CHAPTER_REVIEWERS = {"ch05": "code-reviewer", "ch06": "technical-verifier", "ch07": "documentation-reviewer"}


def session_metrics(
    stream: str, key: str, model: str | None, *, command: str = "", attempt: int | None = None
) -> dict[str, Any]:
    """Summarize one chapter session from its ``stream-json`` log (see ``usage_metrics``)."""
    metrics: dict[str, Any] = {"chapter": key, "model": model or "default"}
    if command:
        declared = usage_metrics.skill_settings(SKILLS, command.lstrip("/"))
        metrics["orchestrator_model"] = declared["model"]
        metrics["effort"] = usage_metrics.effective_effort(declared["effort"])
    if attempt is not None:
        metrics["attempt"] = attempt
    metrics |= usage_metrics.session_usage(stream)
    rounds = re.findall(r"^\s*ROUNDS:\s*(\d+)\s*$", result_text(stream), re.MULTILINE)
    if rounds:
        metrics["rounds"] = int(rounds[-1])
    reviewer = CHAPTER_REVIEWERS.get(key)
    reviews = (metrics.get("ai_calls") or {}).get(f"skill:{reviewer}", 0) if reviewer else 0
    if reviews:
        # Counted from the log, so it does not depend on the orchestrator's own ROUNDS line.
        metrics["rounds_observed"] = reviews - 1
    return metrics


TRANSIENT_PATTERNS = re.compile(
    r"usage limit|rate[ _-]?limit|limit (?:reached|will reset|resets)|\b429\b|overloaded|\b529\b|"
    r"\b50[0234]\b|api error|connection (?:error|reset|refused)|econnreset|etimedout|socket hang up|"
    r"network error|timed? ?out",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SessionOutcome:
    """How a headless Claude Code session ended, for the leaf comment and the retry decision."""

    returncode: int
    subtype: str
    is_error: bool
    turns: int | None
    detail: str

    def classify(self, verdict_found: bool) -> str:
        """Return ``verdict``, ``transient``, ``max-turns``, or ``error``."""
        if verdict_found and self.returncode == 0 and not self.is_error:
            return "verdict"
        if self.subtype == "error_max_turns":
            return "max-turns"
        if self.subtype in {"", "missing"} or TRANSIENT_PATTERNS.search(self.detail):
            return "transient"
        return "error"


def session_outcome(stream: str, returncode: int, stderr: str = "") -> SessionOutcome:
    """Read the result event of a ``stream-json`` log; a missing event means the session did not finish."""
    result: dict[str, Any] | None = None
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            result = event
    if result is None:
        tail = (stderr or stream).strip().splitlines()[-5:]
        return SessionOutcome(returncode, "missing", True, None, " ".join(tail)[-600:])
    turns = result.get("num_turns")
    detail = " ".join(
        str(part)
        for part in (result.get("subtype"), result.get("api_error_status"), result.get("result"), stderr.strip())
        if part
    )
    return SessionOutcome(
        returncode,
        str(result.get("subtype") or ""),
        bool(result.get("is_error")),
        int(turns) if isinstance(turns, int) else None,
        detail[-600:],
    )


def result_text(stream: str) -> str:
    """Return the final result text of a ``--output-format stream-json`` log."""
    text = ""
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            text = str(event.get("result") or "")
    return text


def plugin_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError("Unexpected link in factory plugin")
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


class Runner(PublicationRunner):
    """Delivery runner with the optional session client enabled."""

    last_session: SessionOutcome | None
    runtime_event: dict[str, Any]

    def handoff_stream(self, key: str) -> str:
        stream = (self.log_dir / f"{key}.jsonl").read_text(encoding="utf-8")
        return json.dumps(self.runtime_event, sort_keys=True) + "\n" + stream

    def finish_uploads(self) -> None:
        """Allow the workflow to collect even a blocked chapter's logs only after a complete scan."""
        if self.dry_run:
            return
        redact.uploads(self.log_dir)
        if output := os.environ.get("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8") as handle:
                handle.write("artifacts_safe=true\n")

    def claude(self, chapter: ChapterRun, prompt: str, args: argparse.Namespace) -> str:
        binary = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
        policy = json.loads(claude_runtime.POLICY.read_text())
        version = "dry-run" if self.dry_run else "simulated"
        plugin = Path(getattr(args, "plugin_dir", None) or self.root / PLUGIN_DIR)
        if not self.dry_run and not self.execute:
            version = claude_runtime.probe(binary, policy["minimum"])
            expected = os.environ.get("ELIMS_SESSION_VERSION")
            if os.environ.get("GITHUB_ACTIONS") == "true" and (
                not expected or expected not in {policy["reference"], policy["previous"]}
            ):
                raise ValueError("No qualified session client selected")
            if expected and version != expected:
                raise ValueError("Session client differs from the selected reference")
            if not plugin.is_dir():
                raise ValueError("Missing factory plugin")
            os.environ["DISABLE_AUTOUPDATER"] = "1"
        tree = plugin_hash(plugin)
        model = chapter_model(chapter.key, getattr(args, "model", None))
        settings = usage_metrics.skill_settings(SKILLS, chapter.command.lstrip("/"))
        identity = {
            "chapter": chapter.key,
            "claude_code_version": version,
            "requested_model": model or "default",
            "skill_model": settings["model"],
            "actual_models": [],
            "effort": usage_metrics.effective_effort(settings["effort"]),
            "plugin_sha256": tree,
            "policy_version": POLICY_VERSION,
            "permission_mode": getattr(args, "permission_mode", "default"),
            "max_turns": getattr(args, "max_turns", None),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "external_tools": external_tools.labels(),
        }
        if self.dry_run:
            self.runtime_event = {"kind": "run-started", "data": redact.manifest_start(identity)}
            self.log.append(json.dumps(self.runtime_event, sort_keys=True))
            self.log.append(redact.text(f"planned: claude -p {chapter.command} ..."))
            return chapter.success
        command = [binary, "-p", "--permission-mode", args.permission_mode, "--max-turns", str(args.max_turns)]
        # Headless sessions skip project-enabled plugins, so load the factory plugin explicitly.
        command += ["--plugin-dir", str(plugin)]
        # MCP tool definitions cost context on every turn, so start no MCP server unless the chapter needs one.
        command += ["--strict-mcp-config"]
        if chapter.browser:
            command += ["--mcp-config", str(self.root / ".mcp.json")]
        # Optional external token tools: nothing changes unless ELIMS_RTK or ELIMS_CONTEXT_MODE is on.
        command += external_tools.session_options(chapter.key, self.root, self.log_dir)
        for name, value in external_tools.session_environment(self.root).items():
            os.environ.setdefault(name, value)
        if model:
            command += ["--model", model]
        command += ["--output-format", "stream-json", "--verbose", prompt]
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.last_returncode = 0
        previous = os.environ.get("ELIMS_CHECK_REUSE")
        if chapter.fresh_evidence:
            os.environ["ELIMS_CHECK_REUSE"] = "off"
        stream = ""
        try:
            stream = redact_stream(self.run(command, check=False))
        finally:
            if previous is None:
                os.environ.pop("ELIMS_CHECK_REUSE", None)
            else:
                os.environ["ELIMS_CHECK_REUSE"] = previous
            # Claude reports actual models only in the returned stream.
            identity["actual_models"] = usage_metrics.observed_models(stream)
            self.runtime_event = session_manifest(self.log_dir, identity).events[0]
            # A session may leave files behind even if it never returns a verdict.
            redact.uploads(self.log_dir)
        returncode = self.last_returncode
        (self.log_dir / f"{chapter.key}.jsonl").write_text(stream, encoding="utf-8")
        text = result_text(stream)
        (self.log_dir / f"{chapter.key}-report.md").write_text(text, encoding="utf-8")
        attempt = self.manifest.snapshot()["attempts"].get(chapter.key) if self.manifest else None
        metrics = session_metrics(stream, chapter.key, model, command=chapter.command, attempt=attempt)
        self.metrics.append(metrics)
        verdict = parse_verdict(text, chapter)
        self.last_session = session_outcome(stream, returncode, self.last_stderr)
        kind = self.last_session.classify(verdict is not None)
        if kind == "verdict" and verdict is not None:
            return verdict
        return verdict if verdict and kind != "transient" else f"session-{kind}"


def export_chapter(
    root: Path,
    artifact: Path,
    base: str,
    issue: int,
    chapter: str,
    verdict: str,
    stream: str,
    report: str,
    *,
    contract: ChapterRun | None = None,
) -> None:
    """Snapshot the final tree only. Never upload the session's intermediate commits or raw log directory."""
    if artifact.exists() or artifact.is_symlink() or not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("invalid delivery destination or base")
    artifact = artifact.absolute()
    if artifact.resolve().is_relative_to(root.resolve()):
        raise ValueError("handoff must be outside the candidate workspace")
    with tempfile.TemporaryDirectory(dir=artifact.parent) as work:
        staging = Path(work)
        if verdict in SESSION_STOPS:
            # Never expose a partial tree, stderr or incomplete model output on a failed session.
            marker = staging / "stop.json"
            marker.write_text(json.dumps([issue, chapter, base, verdict]), encoding="utf-8")
            inspect_chapter(root, staging, base, issue, chapter)
            staging.rename(artifact)
            return
        repo = staging / "objects.git"
        repo.mkdir()
        env = quarantine(root, repo)
        index = {"GIT_INDEX_FILE": str(staging / "index"), "GIT_OBJECT_DIRECTORY": str(repo / "objects"), **env}
        handoff_git(root, "read-tree", "HEAD", extra=index)
        handoff_git(root, "add", "-A", extra=index)
        tree = handoff_git(root, "write-tree", extra=index).decode().strip()
        identity = {
            f"GIT_{role}_{field}": value
            for role in ("AUTHOR", "COMMITTER")
            for field, value in (("NAME", "Delivery runner"), ("EMAIL", "delivery@example.invalid"))
        }
        head = (
            handoff_git(
                repo,
                "commit-tree",
                tree,
                "-p",
                base,
                "-m",
                "Delivery snapshot",
                extra={**env, **identity},
            )
            .decode()
            .strip()
        )
        ref = "refs/heads/candidate"
        handoff_git(repo, "update-ref", ref, head, extra=env)
        output = staging / "output"
        output.mkdir()
        handoff_git(repo, "bundle", "create", str(output / PAYLOAD[0]), ref, f"^{base}", extra=env)
        (output / "session.jsonl").write_bytes(redact_stream(stream).encode())
        (output / "report.md").write_bytes(redact.text(report).encode())
        record = {
            "version": 1,
            "base": base,
            "head": head,
            "issue": issue,
            "chapter": chapter,
            "verdict": verdict,
            "sha256": {name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in PAYLOAD},
        }
        (output / "outcome.json").write_text(json.dumps(record), encoding="utf-8")
        inspect_chapter(root, output, base, issue, chapter, contract=contract)
        output.rename(artifact)
