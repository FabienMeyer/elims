"""Append-only delivery run manifest with a derived recovery snapshot."""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import redact


class ManifestError(RuntimeError):
    """Manifest identity, recovery, or retry validation failed."""


def file_hash(path: Path) -> str:
    """Return a SHA-256 digest, failing when an authoritative artifact is absent."""
    if not path.is_file():
        raise ManifestError(f"authoritative artifact is missing: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def artifact_hashes(root: Path, paths: list[str]) -> dict[str, str]:
    return {path: file_hash(root / path) for path in sorted(paths)}


@dataclass
class RunManifest:
    directory: Path
    identity: dict[str, Any]
    events: list[dict[str, Any]]

    remote_tip: str | None = None

    @property
    def event_path(self) -> Path:
        return self.directory / "events.jsonl"

    @property
    def snapshot_path(self) -> Path:
        return self.directory / "run-manifest.json"

    @classmethod
    def open(cls, directory: Path, identity: dict[str, Any]) -> RunManifest:
        directory.mkdir(parents=True, exist_ok=True)
        start = redact.manifest_start(identity)
        safe_identity = start["identity"]
        event_path = directory / "events.jsonl"
        if event_path.is_file() and event_path.stat().st_size:
            manifest = cls.load(directory)
            recorded = manifest.events[0]["data"]
            if recorded["identity"] != safe_identity or recorded.get("identity_sha256") != start.get("identity_sha256"):
                raise ManifestError("run identity changed; start a new run or restore the approved artifacts")
            manifest._write_snapshot()
        else:
            manifest = cls(directory, safe_identity, [])
            manifest.append("run-started", start)
        return manifest

    @classmethod
    def load(cls, directory: Path, *, repair_tail: bool = False) -> RunManifest:
        event_path = directory / "events.jsonl"
        if not event_path.is_file():
            raise ManifestError(f"manifest events are missing: {event_path}")
        events: list[dict[str, Any]] = []
        raw = event_path.read_bytes()
        dropped = 0
        normalize = repair_tail and not raw.endswith(b"\n")
        if normalize:
            tail = raw.rpartition(b"\n")[2]
            try:
                json.loads(tail.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                dropped = len(tail)
                raw = raw[:-dropped]
        for line_number, line in enumerate(raw.splitlines(), 1):
            try:
                event = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ManifestError(f"invalid manifest event at line {line_number}: {error}") from error
            if not isinstance(event, dict):
                raise ManifestError(f"manifest event at line {line_number} is not an object")
            if not events:
                redact.upgrade_start(event)
            events.append(redact.data(event))
        try:
            identity = events[0]["data"]["identity"]
        except (IndexError, KeyError, TypeError) as error:
            raise ManifestError("manifest start event has no valid identity") from error
        manifest = cls(directory, identity, events)
        if normalize:
            event_path.write_bytes(raw if dropped else raw + b"\n")
            if dropped:
                manifest.append("torn-tail-dropped", {"bytes": dropped})
        return manifest

    def event(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        return {
            "sequence": len(self.events) + 1,
            "timestamp": datetime.now(UTC).isoformat(),
            "kind": redact.text(kind),
            "data": redact.data(data),
        }

    def append(self, kind: str, data: dict[str, Any]) -> None:
        self.record(self.event(kind, data))

    def record(self, event: dict[str, Any]) -> None:
        with self.event_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
        self.events.append(event)
        self._write_snapshot()

    def snapshot(self) -> dict[str, Any]:
        sessions = []
        completed: list[str] = []
        attempts: dict[str, int] = {}
        evidence: dict[str, str] = {}
        operations: set[str] = set()
        blocker = None
        outcome = None
        head = None
        next_chapter = None
        for event in self.events:
            kind, data = event["kind"], event.get("data", {})
            if kind == "chapter-started":
                chapter = data["chapter"]
                attempts[chapter] = attempts.get(chapter, 0) + 1
                next_chapter = chapter
            elif kind == "chapter-completed":
                chapter = data["chapter"]
                if chapter not in completed:
                    completed.append(chapter)
                evidence[chapter] = data["report"]
                head = data["head"]
                next_chapter = None
                blocker = None
            elif kind == "chapter-blocked":
                blocker = data
                next_chapter = data["chapter"]
            elif kind in {"blocker-resolved", "chapter-retry"}:
                blocker = None
            elif kind == "operation-completed":
                operations.add(data["key"])
                if "published_head" in data:
                    head = data["published_head"]
            elif kind == "session-usage":
                sessions.append(data)
            elif kind == "run-finished":
                outcome = data["outcome"]
        return {
            "identity": self.identity,
            "sessions": sessions,
            "completed_chapters": completed,
            "attempts": attempts,
            "evidence": evidence,
            "completed_operations": sorted(operations),
            "last_head": head,
            "next_chapter": next_chapter,
            "blocker": blocker,
            "outcome": outcome,
            "event_count": len(self.events),
        }

    def _write_snapshot(self) -> None:
        temporary = self.snapshot_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.snapshot(), indent=2, sort_keys=True), encoding="utf-8")
        temporary.replace(self.snapshot_path)

    def assert_resumable(self, current_head: str) -> None:
        state = self.snapshot()
        if state["blocker"]:
            raise ManifestError("the previous run is blocked; record a human resolution before retrying")
        if state["last_head"] and state["last_head"] != current_head:
            raise ManifestError(f"candidate head changed since the checkpoint: {state['last_head']} != {current_head}")
        if state["outcome"]:
            return

    def start_chapter(self, chapter: str, retry_budget: int, *, retry_id: str = "") -> None:
        attempts = self.snapshot()["attempts"].get(chapter, 0)
        if attempts and (
            not retry_id
            or any(
                event["kind"] == "chapter-started" and event["data"].get("retry_id") == retry_id
                for event in self.events
            )
        ):
            return
        if attempts >= retry_budget:
            raise ManifestError(f"{chapter} exhausted its retry budget of {retry_budget}")
        self.append("chapter-started", {"chapter": chapter, "attempt": attempts + 1, "retry_id": retry_id})

    def complete_chapter(self, chapter: str, head: str, report: str) -> None:
        self.append("chapter-completed", {"chapter": chapter, "head": head, "report": report})

    def block_chapter(self, chapter: str, verdict: str) -> None:
        self.append("chapter-blocked", {"chapter": chapter, "verdict": verdict})

    def resolve_blocker(self, by: str, reason: str) -> None:
        if not self.snapshot()["blocker"]:
            raise ManifestError("the run has no active blocker")
        if not by.strip() or not reason.strip():
            raise ManifestError("blocker resolution requires a human identity and reason")
        self.append("blocker-resolved", {"by": by.strip(), "reason": reason.strip()})

    def operation_key(self, key: str) -> str:
        state = self.snapshot()
        chapter = state["next_chapter"]
        if not chapter:
            return key
        return f"{chapter}:{state['attempts'].get(chapter, 1)}:{key}"

    def operation_completed(self, key: str) -> bool:
        state = self.snapshot()
        done = state["completed_operations"]
        # Before attempt scoping, a recorded key belonged to the original attempt.
        return redact.text(self.operation_key(key)) in done or (
            state["attempts"].get(state["next_chapter"], 1) == 1 and redact.text(key) in done
        )

    def published(self, chapter: str, head: str) -> bool:
        """Only a validated push in this unfinished attempt permits skipping the session."""
        state = self.snapshot()
        if state["next_chapter"] != chapter or state["blocker"] or state["last_head"] != head:
            return False
        key = self.operation_key(f"push:{chapter}")
        return any(
            event["kind"] == "operation-completed"
            and event["data"].get("key") == key
            and event["data"].get("published_head") == head
            for event in self.events
        )

    def complete_operation(self, key: str) -> None:
        if not self.operation_completed(key):
            self.append("operation-completed", {"key": self.operation_key(key)})

    def record_usage(self, metrics: dict[str, Any]) -> None:
        if metrics.get("agents"):
            chapter = metrics["chapter"]
            self.append(
                "session-usage",
                {
                    "chapter": chapter,
                    "attempt": self.snapshot()["attempts"].get(chapter, metrics.get("attempt", 1)),
                    "agents": metrics["agents"],
                    "permission_denials": metrics["permission_denials"],
                    "api_retries": metrics["api_retries"],
                },
            )

    def finish(self, outcome: str) -> None:
        if not self.snapshot()["outcome"]:
            self.append("run-finished", {"outcome": outcome})


@redact.safe_cli
def session_manifest(root: Path, identity: dict[str, Any]) -> RunManifest:
    """Allocate a fresh immutable session record without replacing recovery history."""
    import uuid

    return RunManifest.open(root / "sessions" / uuid.uuid4().hex, identity)


def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    resolve = subparsers.add_parser("resolve", help="record an explicit human resolution for a blocked run")
    resolve.add_argument("--directory", type=Path, required=True)
    resolve.add_argument("--by", required=True)
    resolve.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        run = RunManifest.load(args.directory)
        run.resolve_blocker(args.by, args.reason)
    except ManifestError as error:
        print(redact.text(f"blocked: {error}"), file=sys.stderr)
        return 2
    print(json.dumps(run.snapshot(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
