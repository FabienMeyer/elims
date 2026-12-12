"""Assess exact-commit acceptance and merge readiness without mutating GitHub."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION, human_acceptance_required  # noqa: E402


class MergeReadinessError(ValueError):
    """Readiness evidence is malformed."""


@dataclass(frozen=True)
class MergeReadiness:
    ready: bool
    acceptance_required: bool
    blockers: tuple[str, ...]


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def valid_human_acceptance(receipt: Any, issue: int, commit: str) -> tuple[bool, str]:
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
    return f"the limitation decision does not match: {', '.join(different)}" if different else None


def assess(data: dict[str, Any]) -> MergeReadiness:
    blockers: list[str] = []
    factors = data.get("factors", [])
    if not isinstance(factors, list) or not all(_text(item) for item in factors):
        raise MergeReadinessError("factors must be a list of non-empty strings")
    risk = str(data.get("risk", ""))
    profile = str(data.get("workflow_profile", ""))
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
        valid, reason = valid_human_acceptance(data.get("human_acceptance"), issue, commit)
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
