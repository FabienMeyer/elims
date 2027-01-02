"""Project transitions and journaled publication operations without the session client."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import redact
import runner_checkpoint
from run_manifest import RunManifest
from runner_gates import CHAPTERS, ChapterRun, parse_verdict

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
    pushed: bool = False
    stop_attempted: bool = False
    failed_operation: str = ""

    def run(
        self,
        command: list[str],
        *,
        mutation: bool = False,
        mutation_key: str | None = None,
        check: bool = True,
        timeout: int | None = None,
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
        # Use fixed descriptions for public notes. Never copy command arguments or stderr.
        self.failed_operation = {
            "gh": "gh request",
            "git": "Git operation",
        }.get(command[0], "runner command")
        if str(GITHUB_PR) in command:
            self.failed_operation = "gh pull request operation"
        elif str(GITHUB_PROJECT) in command:
            self.failed_operation = "gh Project operation"
        if command[:2] == ["git", "push"] and mutation_key and self.manifest and self.manifest.remote_tip is not None:
            runner_checkpoint.save_checkpoint(self.root, self.manifest, push=command, key=mutation_key)
            self.pushed = True
            self.failed_operation = ""
            self.log.append(f"published with checkpoint: {shown}")
            return ""
        if self.execute:
            result = self.execute(command, self.root)
        else:
            # Keep workflow command files out of child processes.
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in {"GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ENV", "GITHUB_PATH"}
            }
            result = subprocess.run(  # noqa: S603 - runner supplies argv directly
                command, cwd=self.root, env=env, timeout=timeout, capture_output=True, text=True, check=False
            )
        self.last_stderr = redact.text(result.stderr or "")
        self.last_returncode = result.returncode
        self.log.append(f"ran: {shown} -> {result.returncode}")
        if check and result.returncode != 0:
            raise RuntimeError(f"{shown} failed: {self.last_stderr.strip() or redact.text(result.stdout.strip())}")
        self.failed_operation = ""
        if result.returncode == 0 and command[:2] == ["git", "push"]:
            self.pushed = True
        if result.returncode == 0 and mutation_key and self.manifest:
            self.manifest.complete_operation(mutation_key)
            runner_checkpoint.save_checkpoint(self.root, self.manifest)
        return result.stdout

    def status(
        self, leaf: dict[str, Any], owner: str, project: int, from_status: str, to: str, *, reconcile: bool = False
    ) -> None:
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        command += ["--url", leaf["url"], "--to", to, "--from-status", from_status, "--apply"]
        self.run(
            command,
            mutation=True,
            mutation_key=None if to == "Blocked" or reconcile else f"status:{from_status}->{to}",
        )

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

    def stop(
        self,
        leaf: dict[str, Any],
        config: tuple[str, int, str],
        outcome: str,
        kind: str,
        limitations: Sequence[str] = (),
        *,
        current: str | None = None,
    ) -> None:
        """Report once, even if the Project is unavailable. Attempt both independent writes."""
        owner, project, repo = config
        self.stop_attempted = True
        try:
            self.note(leaf, repo, outcome, kind, limitations)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
            self.log.append("Stop note failed")
            print("Stop note failed. Check issue access.", file=sys.stderr)
        finally:
            status = current or self.project_status(leaf, owner, project)
            if status and status != "Blocked":
                self.status(leaf, owner, project, status, "Blocked")
            elif not status and self.publish and not self.dry_run:
                raise RuntimeError("Cannot determine current Project status for Blocked transition")

    def failure(
        self, leaf: dict[str, Any], config: tuple[str, int, str], chapter: str, stage: str, *, cancelled: bool = False
    ) -> None:
        kind = "cancelled" if cancelled else "harness-error"
        reason = (
            "session cancelled"
            if cancelled
            else (self.failed_operation + " failed" if self.failed_operation else stage)
        )
        if self.pushed:
            reason += " after push"
        self.last_session = None
        self.stop(leaf, config, f"{chapter}: {kind}: {reason}", kind)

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
            "max-turns": "One retry is available within the budget. Then split the leaf or raise --max-turns.",
            "timeout": "One retry is available within the budget. Check the session duration.",
            "cancelled": "The scheduler may retry within the remaining budget.",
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
                reason = " ".join(redact.text(session.detail).split()).replace("<!--", "&lt;!--")
                lines.append(f"- Reason: {reason[:400]}")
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
        self.run(comment, mutation=True)


# The artifact may be produced by untrusted code. Its checksums detect corruption,
# not authorization. Expected identity must come from the trusted job.
SESSION_CONTROLS = (
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".claude/hooks",
    ".claude/skills/sw-factory/skills/shared/hooks",
    ".mcp.json",
)
PAYLOAD = ("candidate.bundle", "session.jsonl", "report.md")
SESSION_STOPS = (
    "session-error",
    "session-transient",
    "session-max-turns",
    "session-timeout",
    "session-cancelled",
    "session-harness-error",
)
MAX_HANDOFF = 32 * 1024 * 1024


@dataclass(frozen=True)
class ChapterOutput:
    verdict: str
    stream: str
    report: str
    patch: bytes
    diagnostic: str = ""
    red_patch: bytes = b""
    red_tree: str = ""


def handoff_git(root: Path, *args: str, extra: dict[str, str] | None = None) -> bytes:
    """Use a local Git process with no inherited credentials or user configuration."""
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/nonexistent/gitconfig",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_TERMINAL_PROMPT": "0",
        **(extra or {}),
    }
    result = subprocess.run(  # noqa: S603
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],  # noqa: S607
        cwd=root,
        env=env,
        capture_output=True,
        timeout=90,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"delivery handoff Git operation failed: {args[0]}")
    return result.stdout


def quarantine(root: Path, directory: Path) -> dict[str, str]:
    objects = handoff_git(root, "rev-parse", "--path-format=absolute", "--git-path", "objects")
    handoff_git(directory, "init", "--bare", "-q")
    return {"GIT_ALTERNATE_OBJECT_DIRECTORIES": os.fsdecode(objects.rstrip(b"\n"))}


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _scan_bytes(raw: bytes, location: str) -> str:
    value = raw.decode("utf-8", errors="surrogateescape")
    secrets = redact.known_values()
    if redact.text(value, secrets) != value or redact._mask_escaped_json(value, secrets) != value:
        raise ValueError("unsafe delivery content" + location)
    return value


def _safe_text(raw: bytes, *, checked_path: str = "") -> str:
    location = f" in {checked_path[:240]}" if checked_path else ""
    value = _scan_bytes(raw, location)
    if "\0" in value or re.search(r"[\udc80-\udcff]", value):
        raise ValueError("unsupported binary delivery content" + location)
    return value


def _scan_png(raw: bytes, path: str, budget: int) -> int:
    """Accept only a bounded metadata-free PNG with unfiltered 8-bit rows."""
    location = f" in {path[:240]}"
    _scan_bytes(raw, location)
    invalid = "unsupported binary delivery content" + location
    if not raw.startswith(PNG_SIGNATURE):
        raise ValueError(invalid)
    offset = len(PNG_SIGNATURE)
    chunks = []
    for kind in (b"IHDR", b"IDAT", b"IEND"):
        length = int.from_bytes(raw[offset : offset + 4], "big")
        end = offset + 8 + length
        if end + 4 > len(raw) or raw[offset + 4 : offset + 8] != kind:
            raise ValueError(invalid)
        if zlib.crc32(raw[offset + 4 : end]) != int.from_bytes(raw[end : end + 4], "big"):
            raise ValueError(invalid)
        chunks.append(raw[offset + 8 : end])
        offset = end + 4
    header, data, trailer = chunks
    if len(header) != 13 or trailer or offset != len(raw):
        raise ValueError(invalid)
    width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", header)
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(color)
    if not width or not height or not channels or depth != 8 or compression or filtering or interlace:
        raise ValueError(invalid)
    stride = 1 + width * channels
    expected = height * stride
    if expected > budget or height > 16384 or width > 16384:
        raise ValueError(invalid)
    inflater = zlib.decompressobj()
    try:
        rows = inflater.decompress(data, expected + 1)
    except zlib.error:
        raise ValueError(invalid) from None
    if len(rows) != expected or not inflater.eof or inflater.unused_data or any(rows[::stride]):
        raise ValueError(invalid)
    _scan_bytes(rows, location)
    # Check tokens split across two or more rows by the filter bytes.
    _scan_bytes(b"".join(rows[i + 1 : i + stride] for i in range(0, expected, stride)), location)
    return expected


def _candidate_patch(repo: Path, env: dict[str, str], base: str, head: str) -> bytes:
    def git(*args: str) -> bytes:
        return handoff_git(repo, *args, extra=env)

    if git("rev-list", "--parents", "-1", head).strip() != f"{head} {base}".encode():
        raise ValueError("unexpected candidate ancestry")
    _safe_text(git("cat-file", "commit", head))
    diff = git("diff-tree", "--no-commit-id", "-r", "--raw", "--no-renames", "-z", base, head)
    records = diff.split(b"\0")[:-1]
    size = 0
    decoded_budget = MAX_HANDOFF
    for metadata, path in zip(records[::2], records[1::2], strict=True):
        name = _safe_text(path)
        parts = name.casefold().split("/")
        if any(part in {"", ".", "..", ".git"} for part in parts) or "\\" in name or not name.isprintable():
            raise ValueError("invalid candidate path")
        if (
            parts[0] == ".github"
            or parts[-1] in {".gitmodules", ".gitattributes", ".mcp.json"}
            or name.endswith("-limitations.json")
        ):
            raise ValueError("protected delivery path")
        old, new, _, blob, _ = metadata.split()
        for mode in (old[1:], new):
            if mode not in {b"000000", b"100644", b"100755"}:
                raise ValueError("unsupported file mode")
        if new != b"000000":
            oid = blob.decode("ascii")
            size += int(git("cat-file", "-s", oid))
            if size > MAX_HANDOFF:
                raise ValueError("candidate too large")
            raw = git("cat-file", "blob", oid)
            if name.endswith(".png") and new == b"100644":
                decoded_budget -= _scan_png(raw, name, decoded_budget)
            else:
                _safe_text(raw, checked_path=name)
    return git("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--binary", base, head)


def inspect_red(repo: Path, env: dict[str, str], base: str, red: str) -> tuple[bytes, str]:
    from red_state import is_test_path
    from review_anchor import EXCLUDED_PATHS

    def git(*args: str) -> bytes:
        return handoff_git(repo, *args, extra=env)

    patch = _candidate_patch(repo, env, base, red)
    if git("ls-tree", red, "--", *EXCLUDED_PATHS):
        raise ValueError("Red snapshot includes excluded evidence")
    paths = git("diff", "--name-only", "--no-renames", "-z", base, red).decode().split("\0")[:-1]
    tests = [path for path in paths if not any(path.startswith(prefix + "/") for prefix in EXCLUDED_PATHS)]
    if not tests or not all(is_test_path(path, []) for path in tests):
        raise ValueError("Red snapshot must change tests only")
    return patch, git("rev-parse", red + "^{tree}").decode().strip()


def rebuild_red(root: Path, base: str, result: ChapterOutput) -> str:
    """Rebuild from checked bytes without importing session history or touching the candidate index."""
    from red_state import TOOL_IDENTITY

    with tempfile.TemporaryDirectory() as directory:
        patch = Path(directory) / "red.patch"
        patch.write_bytes(result.red_patch)
        env = {"GIT_INDEX_FILE": str(Path(directory) / "index")}
        handoff_git(root, "read-tree", base, extra=env)
        handoff_git(root, "apply", "--cached", "--whitespace=nowarn", "--", str(patch), extra=env)
        tree = handoff_git(root, "write-tree", extra=env).decode().strip()
        if tree != result.red_tree:
            raise ValueError("Red reconstruction mismatch")
        return (
            handoff_git(root, "commit-tree", tree, "-p", base, "-m", "Verified Red snapshot", extra=TOOL_IDENTITY)
            .decode()
            .strip()
        )


def inspect_chapter(
    root: Path, artifact: Path, base: str, issue: int, chapter: str, *, contract: ChapterRun | None = None
) -> ChapterOutput:
    """Read only the declared files. Never check out, import or execute the candidate."""
    if not artifact.is_dir() or artifact.is_symlink():
        raise ValueError("missing or unsafe delivery directory")
    files = {p.name for p in artifact.iterdir()}
    if files == {"stop.json"}:
        stop = artifact / "stop.json"
        if stop.is_symlink() or not stop.is_file() or stop.stat().st_size > 256:
            raise ValueError("invalid stop marker")
        raw = _safe_text(stop.read_bytes())
        for reason in SESSION_STOPS:
            if raw == json.dumps([issue, chapter, base, reason]):
                return ChapterOutput(reason, "", "", b"")
            for code in (
                "init-failed",
                "permission-denied",
                "missing-result",
                "process-error",
                "client-error",
                "missing-verdict",
            ):
                if raw == json.dumps([issue, chapter, base, reason, code]):
                    return ChapterOutput(reason, "", "", b"", code)
        raise ValueError("unrecognized stop marker")
    if files != {*PAYLOAD, "outcome.json"}:
        raise ValueError("unexpected delivery files")
    content = {}
    for name in (*PAYLOAD, "outcome.json"):
        path = artifact / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_HANDOFF:
            raise ValueError("invalid delivery file")
        content[name] = path.read_bytes()

    def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate delivery field")
        return fields

    record = json.loads(_safe_text(content["outcome.json"]), object_pairs_hook=unique_fields)
    if not isinstance(record, dict):
        raise ValueError("invalid outcome")
    head = record.get("head")
    verdict = record.get("verdict")
    if not all(isinstance(oid, str) and re.fullmatch("[0-9a-f]{40}", oid) for oid in (base, head)):
        raise ValueError("invalid commit ID")
    expected = {
        "version": 1,
        "base": base,
        "head": head,
        "issue": issue,
        "chapter": chapter,
        "verdict": verdict,
        "sha256": {name: hashlib.sha256(content[name]).hexdigest() for name in PAYLOAD},
    }
    if record != expected or type(record["version"]) is not int or type(record["issue"]) is not int:
        raise ValueError("delivery identity or digest mismatch")
    stream = _safe_text(content["session.jsonl"])
    report = _safe_text(content["report.md"])
    expected_chapter = contract or CHAPTERS.get(chapter)
    if not expected_chapter or chapter != expected_chapter.key or verdict not in expected_chapter.verdicts:
        raise ValueError("unknown chapter outcome")
    if parse_verdict(report, expected_chapter) != verdict:
        raise ValueError("inconsistent chapter report")
    with tempfile.TemporaryDirectory() as work:
        repo = Path(work)
        env = quarantine(root, repo)
        bundle = repo / "candidate.bundle"
        bundle.write_bytes(content["candidate.bundle"])
        refs = handoff_git(repo, "bundle", "list-heads", str(bundle), extra=env)
        expected_refs = f"{head} refs/heads/candidate\n".encode()
        red = None
        if chapter == "ch05" and verdict == CHAPTERS["ch05"].success:
            red = re.fullmatch(re.escape(expected_refs) + rb"([a-f0-9]{40}) refs/heads/red\n", refs)
            if not red:
                raise ValueError("missing or invalid Red snapshot")
        elif refs != expected_refs:
            raise ValueError("unexpected candidate reference")
        handoff_git(repo, "-c", "transfer.fsckObjects=true", "bundle", "unbundle", str(bundle), extra=env)
        patch = _candidate_patch(repo, env, base, head)
        red_patch, red_tree = inspect_red(repo, env, base, red[1].decode()) if red else (b"", "")
    return ChapterOutput(verdict, stream, report, patch, red_patch=red_patch, red_tree=red_tree)
