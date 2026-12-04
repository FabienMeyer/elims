"""Assess normalized passive-security evidence for a Chapter 6 candidate."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION  # noqa: E402

DATABASE_SCANNERS = frozenset({"osv-scanner", "trivy-filesystem", "trivy-image", "grype"})
MAX_DATABASE_AGE = timedelta(days=7)


class SecurityReceiptError(ValueError):
    """Security evidence is malformed."""


@dataclass(frozen=True)
class SecurityAssessment:
    action: str
    required_scanners: tuple[str, ...]
    blockers: tuple[str, ...]


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def required_scanners(changed_files: list[str]) -> tuple[str, ...]:
    paths = [value.replace("\\", "/").lower() for value in changed_files]
    names = {PurePosixPath(path).name for path in paths}
    required = {"gitleaks", "trivy-filesystem"}
    if any(path.startswith(".github/") for path in paths):
        required.add("zizmor")
    if names & {"uv.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "requirements.txt"}:
        required.add("osv-scanner")
    if any("dockerfile" in name or "compose" in name for name in names):
        required.add("trivy-image")
    return tuple(sorted(required))


def _timestamp(value: Any, field: str) -> datetime:
    if not _text(value):
        raise SecurityReceiptError(f"{field} requires an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise SecurityReceiptError(f"{field} is not a valid ISO-8601 timestamp") from error
    if parsed.tzinfo is None:
        raise SecurityReceiptError(f"{field} must include a timezone")
    return parsed.astimezone(UTC)


def assess(
    receipt: dict[str, Any],
    *,
    now: datetime | None = None,
    expected_profile: str | None = None,
    expected_factors: list[str] | None = None,
    expected_anchor: str | None = None,
) -> SecurityAssessment:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    factors = receipt.get("factors", [])
    changed = receipt.get("changed_files", [])
    if not isinstance(factors, list) or not all(_text(item) for item in factors):
        raise SecurityReceiptError("factors must be a list of non-empty strings")
    if not isinstance(changed, list) or not all(_text(item) for item in changed):
        raise SecurityReceiptError("changed_files must be a list of non-empty strings")
    required = required_scanners(changed)
    blockers: list[str] = []
    if receipt.get("policy_version") != POLICY_VERSION:
        blockers.append(f"policy_version must be {POLICY_VERSION}")
    if expected_profile and receipt.get("workflow_profile") != expected_profile:
        blockers.append(f"workflow_profile must match {expected_profile}")
    if expected_factors is not None and set(factors) != set(expected_factors):
        blockers.append("factors do not match the approved factors")
    if expected_anchor and receipt.get("review_anchor") != expected_anchor:
        blockers.append("review_anchor does not match the candidate")
    if not _text(receipt.get("verifier")):
        blockers.append("independent verifier identity is required")

    scanners = receipt.get("scanners", [])
    if not isinstance(scanners, list) or not all(isinstance(item, dict) for item in scanners):
        raise SecurityReceiptError("scanners must be a list of objects")
    by_name = {str(item.get("name")): item for item in scanners}
    for name in required:
        item = by_name.get(name)
        if item is None:
            blockers.append(f"{name}: required scanner evidence is missing")
            continue
        if item.get("status") != "pass":
            blockers.append(f"{name}: required scanner status is not pass")
        if not _text(item.get("version")) or not _text(item.get("artifact")) or not _text(item.get("command")):
            blockers.append(f"{name}: version, artifact, and command are required")
        if name in DATABASE_SCANNERS:
            updated = _timestamp(item.get("database_updated_at"), f"{name}.database_updated_at")
            if now - updated > MAX_DATABASE_AGE or updated > now + timedelta(minutes=5):
                blockers.append(f"{name}: advisory database evidence is stale or future-dated")

    exceptions = receipt.get("exceptions", [])
    if not isinstance(exceptions, list) or not all(isinstance(item, dict) for item in exceptions):
        raise SecurityReceiptError("exceptions must be a list of objects")
    for item in exceptions:
        if any(not _text(item.get(field)) for field in ("finding", "owner", "reason", "expires")):
            blockers.append("every exception requires finding, owner, reason, and expiry")
            continue
        try:
            expires = date.fromisoformat(item["expires"])
        except ValueError:
            blockers.append(f"{item['finding']}: exception expiry is invalid")
            continue
        if expires < now.date():
            blockers.append(f"{item['finding']}: security exception expired")

    active = receipt.get("active_scan", {})
    if not isinstance(active, dict):
        raise SecurityReceiptError("active_scan must be an object")
    if active.get("enabled") is not False:
        blockers.append("active scanning is outside the passive security gate")
    return SecurityAssessment("block" if blockers else "pass", required, tuple(blockers))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        value = json.loads(args.receipt.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise SecurityReceiptError("security receipt must be an object")
        result = assess(value)
    except (OSError, json.JSONDecodeError, SecurityReceiptError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(result), indent=2, sort_keys=True))
    return 0 if result.action == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
