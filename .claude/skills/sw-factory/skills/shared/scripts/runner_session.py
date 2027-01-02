"""Headless chapter sessions, output capture, metrics and result classification."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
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
    metrics |= usage_metrics.session_usage(stream, command=command)
    rounds = re.findall(r"^\s*ROUNDS:\s*(\d+)\s*$", result_text(stream), re.MULTILINE)
    if rounds:
        metrics["rounds"] = int(rounds[-1])
    reviewer = CHAPTER_REVIEWERS.get(key)
    reviews = (metrics.get("ai_calls") or {}).get(f"skill:{reviewer}", 0) if reviewer else 0
    if reviews:
        # Counted from the log, so it does not depend on the orchestrator's own ROUNDS line.
        metrics["rounds_observed"] = reviews - 1
    return metrics


def retryable_status(value: object) -> bool:
    return type(value) is int and (value == 429 or 500 <= value <= 599)


@dataclass(frozen=True)
class SessionOutcome:
    """A structured end state. Detail is diagnostic only."""

    returncode: int
    subtype: str
    is_error: bool
    turns: int | None
    detail: str
    interruption: str | None = None
    init_failed: bool = False
    retryable: bool = False
    retries: int = 0
    denials: int = 0
    mode: str = "unknown"

    def diagnostic(self) -> str:
        if self.denials:
            return "permission-denied"
        if self.init_failed:
            return "init-failed"
        if self.subtype == "missing":
            return "missing-result"
        if self.returncode:
            return "process-error"
        if self.is_error:
            return "client-error"
        return "missing-verdict"

    def classify(self, verdict_found: bool) -> str:
        if self.interruption:
            return self.interruption
        if self.returncode in {-signal.SIGINT, -signal.SIGTERM, 130, 143}:
            return "cancelled"
        if self.init_failed or self.denials:
            return "error"
        if self.subtype == "error_max_turns":
            return "max-turns"
        if self.retryable:
            return "transient"
        if verdict_found and self.returncode == 0 and self.subtype == "success" and not self.is_error:
            return "verdict"
        return "error"


def valid_init(event: dict[str, Any], required: set[str]) -> bool:
    plugins = event.get("plugins")
    servers = event.get("mcp_servers", [])
    if not isinstance(plugins, list) or not isinstance(servers, list) or event.get("plugin_errors"):
        return False
    if any(not isinstance(p, dict) or p.get("error") or p.get("status") in ("failed", "error") for p in plugins):
        return False
    if not any(p.get("name") == "sw-factory" for p in plugins):
        return False
    statuses = {
        server.get("name"): server.get("status")
        for server in servers
        if isinstance(server, dict) and isinstance(server.get("name"), str)
    }
    return all(statuses.get(name) == "connected" for name in required)


def session_outcome(
    stream: str,
    returncode: int,
    stderr: str = "",
    *,
    required_servers: set[str] | None = None,
    require_init: bool = False,
    expected_mode: str | None = None,
    interruption: str | None = None,
) -> SessionOutcome:
    """Use only typed events and process state. Never classify diagnostic prose."""
    result = None
    initialized = False
    denials = 0
    mode = "unknown"
    failed = False
    retries = 0
    network = False
    exhausted = False
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "permission_denied" or event.get("subtype") == "permission_denied":
            denials += 1
        if event.get("type") == "result":
            if event.get("permission_denials"):
                denied = event["permission_denials"]
                denials = max(denials, len(denied) if isinstance(denied, list) else 1)
            failed |= result is not None
            result = event
        elif event.get("type") == "system":
            if event.get("subtype") == "init":
                mode = event.get("permissionMode")
                if not isinstance(mode, str) or mode not in {
                    "auto",
                    "default",
                    "acceptEdits",
                    "plan",
                    "dontAsk",
                    "bypassPermissions",
                }:
                    mode = "unknown"
                failed |= initialized or (expected_mode is not None and mode != expected_mode)
                initialized = True
                failed |= not valid_init(event, required_servers or set())
            elif event.get("subtype") == "api_retry":
                retries += 1
                status = event.get("error_status", event.get("api_error_status"))
                network = event.get("error", event.get("error_code")) in (
                    "network_error",
                    "connection_error",
                    "api_connection_error",
                    "ECONNRESET",
                    "ETIMEDOUT",
                )
                attempt, limit = event.get("attempt"), event.get("max_retries")
                exhausted = (
                    retryable_status(status) and type(attempt) is int and type(limit) is int and attempt >= limit > 0
                )
    if result is None:
        return SessionOutcome(
            returncode,
            "missing",
            True,
            None,
            stderr.strip()[-600:],
            interruption,
            failed,
            network or exhausted,
            retries,
            denials,
            mode,
        )
    failed |= (require_init or bool(required_servers)) and not initialized
    subtype = str(result.get("subtype") or ("missing" if require_init else "success"))
    status = result.get("api_error_status")
    error = result.get("is_error", False) is not False or status is not None
    transient = retryable_status(status) or (
        status is None and exhausted and (error or subtype == "error_during_execution")
    )
    turns = result.get("num_turns")
    detail = " ".join(str(value) for value in (subtype, status, result.get("result"), stderr.strip()) if value)
    return SessionOutcome(
        returncode,
        subtype,
        error,
        turns if type(turns) is int else None,
        detail[-600:],
        interruption,
        failed,
        transient,
        retries,
        denials,
        mode,
    )


def cancel_session(signum: int, frame: Any) -> None:
    raise KeyboardInterrupt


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


def session_settings(candidate: Path) -> str:
    """Bind both guards to the runner checkout, independent of the working directory."""
    groups = []
    for matcher, script in (("Bash|PowerShell", "guard_gated_mutations.py"), ("mcp__.*", "guard_mcp.py")):
        path = SHARED / "hooks" / script
        if path.resolve(strict=True) != path or not path.is_file() or path.is_relative_to(candidate.resolve()):
            raise ValueError("Session guard must be a regular file outside the candidate")
        hook = {
            "type": "command",
            "command": shlex.join([sys.executable, "-I", "-S", str(path)]),
            "shell": "bash",
            "timeout": 15,
            "onFailure": "block",
        }
        groups.append({"matcher": matcher, "hooks": [hook]})
    return json.dumps({"hooks": {"PreToolUse": groups}})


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
        if not self.dry_run and any(
            os.environ.get(key) for key in ("ELIMS_APP_PRIVATE_KEY", "ELIMS_BOT_TOKEN", "ELIMS_AUTOMATION_TOKEN")
        ):
            raise ValueError("Automation credential present in session environment")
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
        if getattr(args, "role", None) == "session":
            # Ignore user/project/local settings, including candidate-controlled hook commands.
            command += ["--setting-sources", "", "--settings", session_settings(self.root)]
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
        interruption = None
        self.last_stderr = ""
        main_thread = threading.current_thread() is threading.main_thread()
        previous_handler = signal.getsignal(signal.SIGTERM)
        try:
            if main_thread:
                signal.signal(signal.SIGTERM, cancel_session)
            timeout = int(os.environ.get("ELIMS_SESSION_TIMEOUT_SECONDS", "3600"))
            if timeout <= 0:
                raise ValueError("Invalid session timeout")
            stream = redact_stream(self.run(command, check=False, timeout=timeout))
        except subprocess.TimeoutExpired:
            interruption = "timeout"
            self.last_returncode = 124
        except KeyboardInterrupt:
            interruption = "cancelled"
            self.last_returncode = 130
        except (OSError, ValueError, subprocess.SubprocessError):
            interruption = "harness-error"
            self.last_returncode = 1
        finally:
            if main_thread:
                signal.signal(signal.SIGTERM, previous_handler)
            if previous is None:
                os.environ.pop("ELIMS_CHECK_REUSE", None)
            else:
                os.environ["ELIMS_CHECK_REUSE"] = previous
            # Claude reports actual models only in the returned stream.
            identity["actual_models"] = usage_metrics.observed_models(stream)
            record = session_manifest(self.log_dir, identity)
            self.runtime_event = record.events[0]
            # A session may leave files behind even if it never returns a verdict.
            redact.uploads(self.log_dir)
        returncode = self.last_returncode
        (self.log_dir / f"{chapter.key}.jsonl").write_text(stream, encoding="utf-8")
        text = result_text(stream)
        (self.log_dir / f"{chapter.key}-report.md").write_text(text, encoding="utf-8")
        attempt = self.manifest.snapshot()["attempts"].get(chapter.key) if self.manifest else None
        metrics = session_metrics(stream, chapter.key, model, command=chapter.command, attempt=attempt)
        record.record_usage(metrics)
        self.metrics.append(metrics)
        verdict = parse_verdict(text, chapter)
        required = {"playwright"} if chapter.browser else set()
        if "--disallowedTools" in command[:-1]:
            required.add("context-mode")
        self.last_session = session_outcome(
            stream,
            returncode,
            self.last_stderr,
            interruption=interruption,
            required_servers=required if not self.execute else set(),
            require_init=self.execute is None,
            expected_mode=args.permission_mode if self.execute is None else None,
        )
        kind = self.last_session.classify(verdict is not None)
        record.append(
            "session-ended",
            {
                "state": kind,
                "exit": returncode,
                "api_retries": self.last_session.retries,
                "permission_mode": self.last_session.mode,
                "permission_denials": self.last_session.denials,
            },
        )
        if kind == "verdict" and verdict is not None:
            return verdict
        return f"session-{kind}"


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
    outcome: SessionOutcome | None = None,
) -> None:
    """Export the final tree and required Red state without session history or raw logs."""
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
            payload = [issue, chapter, base, verdict]
            if outcome is not None:
                payload.append(outcome.diagnostic())
                print(f"Session stopped: {verdict} ({outcome.diagnostic()})")
            marker.write_text(json.dumps(payload), encoding="utf-8")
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
        refs = [ref]
        if chapter == "ch05" and verdict == "implementation-complete":
            pinned = f"refs/elims/red/ISSUE-{issue}"
            parents = handoff_git(root, "rev-list", "--parents", "-1", pinned).decode().split()
            if parents[1:] != [base]:
                raise ValueError("Red parent must be the session start commit")
            red_tree = handoff_git(root, "rev-parse", parents[0] + "^{tree}").decode().strip()
            red = (
                handoff_git(repo, "commit-tree", red_tree, "-p", base, "-m", "Red snapshot", extra={**env, **identity})
                .decode()
                .strip()
            )
            handoff_git(repo, "update-ref", "refs/heads/red", red, extra=env)
            refs.append("refs/heads/red")
        handoff_git(repo, "bundle", "create", str(output / PAYLOAD[0]), *refs, f"^{base}", extra=env)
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
