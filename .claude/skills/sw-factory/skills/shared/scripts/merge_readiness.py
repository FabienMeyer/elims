"""Assess exact-commit acceptance and merge readiness without mutating GitHub."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION, effective_policy, human_acceptance_required  # noqa: E402

GATE_OFFLINE: ContextVar[bool] = ContextVar("gate_offline", default=False)


@dataclass(frozen=True)
class GateRecord:
    actor: str
    action: str
    pull_request: int
    commit: str
    sha256: str | None = None


def strict_gates() -> bool:
    return os.environ.get("ELIMS_AUTHENTICATED_GATES") == "1"


def _logins(name: str) -> set[str]:
    return {login.casefold() for login in re.split(r"[,\s]+", os.environ.get(name, "")) if login}


def automation_identity(name: str) -> bool:
    login = name.strip().casefold().removeprefix("@")
    return (
        login in {"elims autopilot", "github-actions", "dependabot", "renovate"}
        or login.endswith("[bot]")
        or login in _logins("ELIMS_AUTOMATION_LOGIN")
    )


def comment_author(comment: dict[str, Any], *, allow_automation: bool = False) -> bool:
    """Trust the GitHub account, never a claimed author or repository association."""
    user = comment.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    if not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9-]+(?:\[bot\])?", login):
        return False
    login = login.casefold()
    if login == os.environ.get("ELIMS_AUTOMATION_LOGIN", "").strip().casefold():
        return allow_automation
    return (
        comment.get("performed_via_github_app") is None
        and user.get("type", "User") == "User"
        and not automation_identity(login)
        and login in _logins("ELIMS_GATE_OWNERS")
    )


def comment_pages(data: Any) -> list[dict[str, Any]]:
    """Flatten GitHub CLI --paginate --slurp output in chronological order."""
    if not isinstance(data, list) or not all(isinstance(page, list) for page in data):
        raise ValueError("invalid GitHub comment pages")
    return [comment for page in data for comment in page if isinstance(comment, dict)]


def github_gate_data(endpoint: str) -> Any:
    """Read only from the repository selected by the trusted environment."""
    repo = os.environ.get("GITHUB_REPOSITORY") or os.environ.get("GH_REPO", "")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or ".." in repo:
        raise ValueError("missing trusted repository")
    paged = endpoint.endswith(("/reviews", "/events", "/files"))
    command = ["gh", "api", "--hostname", "github.com"]
    if paged:
        command.extend(["--paginate", "--slurp"])
    command.append(f"repos/{repo}/{endpoint}")
    response = subprocess.run(command, capture_output=True, check=True, timeout=30)  # noqa: S603
    value = json.loads(response.stdout)
    if paged:
        if not isinstance(value, list) or not all(isinstance(page, list) for page in value):
            raise ValueError("invalid GitHub pages")
        return [item for page in value for item in page]
    return value


def configured_owner(login: str) -> bool:
    """Check attribution against configured human logins without authenticating a GitHub event."""
    return (
        isinstance(login, str)
        and re.fullmatch(r"[A-Za-z0-9-]+", login) is not None
        and login.casefold() in _logins("ELIMS_GATE_OWNERS")
        and not automation_identity(login)
    )


def _owner(user: dict[str, Any]) -> str:
    login = user.get("login", "")
    if user.get("type") == "User" and configured_owner(login):
        return login
    return ""


def _action(pr: int, pull: dict[str, Any], commit: str, label: str) -> tuple[str, str] | None:
    latest: dict[str, tuple[str, str]] = {}
    for review in github_gate_data(f"pulls/{pr}/reviews"):
        actor = _owner(review["user"])
        if not actor or review["state"] not in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            continue
        if (
            review["state"] == "APPROVED"
            and review.get("commit_id") == commit
            and review.get("performed_via_github_app") is None
        ):
            latest[actor.casefold()] = (actor, "review")
        else:
            latest.pop(actor.casefold(), None)
    if latest:
        return next(iter(latest.values()))
    if label not in {item["name"] for item in pull["labels"]}:
        return None
    for event in reversed(github_gate_data(f"issues/{pr}/events")):
        if event["event"] not in {"labeled", "unlabeled"} or event["label"]["name"] != label:
            continue
        actor = _owner(event["actor"])
        # An ordinary label without a commit ID cannot prove which open PR head was seen.
        if actor and event["event"] == "labeled" and event.get("performed_via_github_app") is None:
            if event.get("commit_id") == commit:
                return actor, label
            if (
                event.get("commit_id") is None
                and pull.get("merged") is True
                and datetime.fromisoformat(event["created_at"]) > datetime.fromisoformat(pull["merged_at"])
            ):
                return actor, label
        return None
    return None


def authenticated_gate(
    pr: object, *, commit: str = "", issue: int | None = None, path: str = "", content: bytes = b""
) -> GateRecord | None:
    """The PR number is a locator only. Derive the proof from GitHub on each check."""
    if GATE_OFFLINE.get() or not _logins("ELIMS_GATE_OWNERS") or not re.fullmatch("[1-9][0-9]{0,9}", str(pr)):
        return None
    number = int(str(pr))
    try:
        pull = github_gate_data(f"pulls/{number}")
        head = pull["head"]["sha"]
        if not re.fullmatch("[a-f0-9]{40}", head):
            return None
        if issue is not None and (
            type(issue) is not int
            or commit != head
            or not re.fullmatch(rf"[a-z]+/{issue}-[a-z0-9-]+", pull["head"]["ref"])
        ):
            return None
        action = _action(number, pull, head, "elims-accepted" if issue is not None else "elims-approved")
        if not action:
            return None
        digest = None
        if issue is None:
            limitation = re.fullmatch(r"docs/product/traceability/ISSUE-[1-9][0-9]*-limitations\.json", path)
            if not limitation and (not re.fullmatch(r"docs/[A-Za-z0-9_./-]+\.md", path) or ".." in path):
                return None
            files = github_gate_data(f"pulls/{number}/files")
            if not any(item["filename"] == path and item["status"] != "removed" for item in files):
                return None
            blob = github_gate_data(f"contents/{path}?ref={head}")
            if blob["encoding"] != "base64" or base64.b64decode(blob["content"]) != content:
                return None
            digest = hashlib.sha256(content).hexdigest()
        if github_gate_data(f"pulls/{number}")["head"]["sha"] != head:
            return None
        return GateRecord(*action, number, head, digest)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError):
        return None


def gate_allowed(record: GateRecord | None, subject: str) -> bool:
    if record:
        return True
    if strict_gates():
        return False
    print(f"warning: {subject} lacks authenticated owner evidence", file=sys.stderr)
    return True


class MergeReadinessError(ValueError):
    """Readiness evidence is malformed."""


@dataclass(frozen=True)
class MergeReadiness:
    ready: bool
    acceptance_required: bool
    blockers: tuple[str, ...]


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def valid_human_acceptance(receipt: Any, issue: int, commit: str, *, pr: int | None = None) -> tuple[bool, str]:
    if not isinstance(receipt, dict):
        return False, "structured human acceptance receipt is missing"
    required = ("executor", "executed_at", "environment", "evidence")
    if any(not _text(receipt.get(name)) for name in required):
        return False, "human acceptance identity, date, environment, and evidence are required"
    if receipt.get("policy_version") != POLICY_VERSION:
        return False, f"human acceptance policy_version must be {POLICY_VERSION}"
    if receipt.get("source") != "human-supplied" or receipt.get("outcome") != "human-accepted":
        return False, "acceptance must preserve an explicit human-accepted decision"
    if receipt.get("issue") != issue or receipt.get("candidate_commit") != commit:
        return False, "human acceptance does not match the issue and exact candidate commit"
    scenarios = receipt.get("scenarios")
    if (
        not isinstance(scenarios, list)
        or not scenarios
        or any(not isinstance(item, dict) or item.get("result") != "pass" for item in scenarios)
    ):
        return False, "every required human scenario must have an explicit pass"
    locator = receipt.get("gate_pr", pr)
    record = None
    if (pr is None or locator == pr) and not any(
        automation_identity(str(receipt.get(key, ""))) for key in ("executor", "approved_by")
    ):
        record = authenticated_gate(locator, commit=commit, issue=issue)
    if not gate_allowed(record, f"acceptance #{issue}"):
        return False, "missing authenticated owner acceptance for this PR and commit"
    return True, ""


def receipt_digest(receipt: dict[str, Any]) -> str:
    """Return the SHA-256 digest of a receipt's content, independent of its formatting."""
    return hashlib.sha256(json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def limitation_decision(
    issue: int, receipt: dict[str, Any], escalations: Sequence[str], by: str, reason: str, date: str
) -> dict[str, Any]:
    """Return the record of a human decision that accepts exactly ``escalations`` of one Chapter 6 receipt."""
    return {
        "policy_version": POLICY_VERSION,
        "source": "human-supplied",
        "issue": issue,
        "review_anchor": receipt.get("review_anchor"),
        "receipt_sha256": receipt_digest(receipt),
        "accepted": list(escalations),
        "accepted_by": by.strip(),
        "accepted_at": date,
        "reason": reason.strip(),
    }


def limitation_decision_problem(
    decision: Any, issue: int, receipt: dict[str, Any], escalations: Sequence[str]
) -> str | None:
    """Return why ``decision`` does not accept exactly these escalations of this receipt, or ``None``."""
    if not isinstance(decision, dict):
        return "the limitation decision is missing or malformed"
    if any(not _text(decision.get(name)) for name in ("accepted_by", "accepted_at", "reason")):
        return "the limitation decision needs a human name, a date, and a reason"
    expected = limitation_decision(
        issue, receipt, escalations, decision["accepted_by"], decision["reason"], decision["accepted_at"]
    )
    different = sorted(name for name, value in expected.items() if decision.get(name) != value)
    if different:
        return f"the limitation decision does not match: {', '.join(different)}"
    actor = decision["accepted_by"]
    if automation_identity(actor):
        return "automation cannot accept limitations"
    record = authenticated_gate(
        decision.get("gate_pr"),
        path=f"docs/product/traceability/ISSUE-{issue}-limitations.json",
        content=(json.dumps(decision, indent=2, sort_keys=True) + "\n").encode(),
    )
    if record and record.actor.casefold() != actor.strip().removeprefix("@").casefold():
        return "the limitation decision names a different approver"
    if not gate_allowed(record, f"limitations #{issue}"):
        return "missing authenticated owner approval for the limitation decision"
    return None


def assess(data: dict[str, Any]) -> MergeReadiness:
    blockers: list[str] = []
    factors = data.get("factors", [])
    if not isinstance(factors, list) or not all(_text(item) for item in factors):
        raise MergeReadinessError("factors must be a list of non-empty strings")
    risk = str(data.get("risk", ""))
    profile = str(data.get("workflow_profile", ""))
    paths = data.get("changed_paths", [])
    if not isinstance(paths, list) or not all(_text(path) for path in paths):
        raise MergeReadinessError("changed_paths must be a list of non-empty strings")
    profile, factors = effective_policy(profile, factors, paths)
    required = human_acceptance_required({f"risk:{risk}"}, profile, factors)
    commit = str(data.get("candidate_commit", ""))
    issue = data.get("issue")
    if data.get("policy_version") != POLICY_VERSION:
        blockers.append(f"policy_version must be {POLICY_VERSION}")
    if not isinstance(issue, int) or issue < 1 or not _text(commit):
        blockers.append("positive issue number and candidate commit are required")
    if data.get("observed_head") != commit:
        blockers.append("pull-request head changed after evidence was recorded")
    if data.get("ci_conclusion") != "success":
        blockers.append("CI must succeed on the exact candidate commit")
    if data.get("pull_request_draft") is not False:
        blockers.append("pull request must be ready for review")
    if data.get("project_status") != "Ready to merge":
        blockers.append("issue Project status must be Ready to merge")
    if data.get("verification_action") != "pass" or data.get("verification_confidence") != "high":
        blockers.append("Chapter 6 requires a high/pass assessment")
    if data.get("documentation_action") != "pass":
        blockers.append("Chapter 7 requires a pass assessment")
    unresolved = data.get("unresolved_blockers", [])
    if not isinstance(unresolved, list):
        raise MergeReadinessError("unresolved_blockers must be a list")
    if unresolved:
        blockers.append("unresolved blockers remain")
    if required:
        valid, reason = valid_human_acceptance(data.get("human_acceptance"), issue, commit, pr=data.get("gate_pr"))
        if not valid:
            blockers.append(reason)
    elif risk != "low" or profile not in {"trivial", "standard"}:
        blockers.append("automatic acceptance waiver is limited to low-risk trivial or standard changes")
    return MergeReadiness(not blockers, required, tuple(blockers))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--acceptance-issue", type=int)
    parser.add_argument("--acceptance-commit")
    args = parser.parse_args(argv)
    try:
        value = json.loads(args.receipt.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise MergeReadinessError("merge-readiness receipt must be an object")
        if args.acceptance_issue is not None or args.acceptance_commit is not None:
            if args.acceptance_issue is None or not args.acceptance_commit:
                raise MergeReadinessError("acceptance validation requires both issue and commit")
            valid, reason = valid_human_acceptance(value, args.acceptance_issue, args.acceptance_commit)
            if not valid:
                raise MergeReadinessError(reason)
            print(json.dumps({"valid": True, "issue": args.acceptance_issue, "commit": args.acceptance_commit}))
            return 0
        result = assess(value)
    except (OSError, json.JSONDecodeError, MergeReadinessError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(result), indent=2, sort_keys=True))
    return 0 if result.ready else 1


if __name__ == "__main__":
    sys.exit(main())
