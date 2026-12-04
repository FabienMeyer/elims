"""Assess a machine-readable Chapter 6 evidence receipt."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION, evidence_contract  # noqa: E402

VALID_RESULTS = {"pass", "not-applicable", "fail", "skipped"}


class VerificationReceiptError(ValueError):
    """The receipt cannot support a Chapter 6 decision."""


@dataclass(frozen=True)
class Assessment:
    confidence: str
    action: str
    required_evidence: tuple[str, ...]
    blockers: tuple[str, ...]
    escalations: tuple[str, ...]


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def assess(
    receipt: dict[str, Any],
    expected_profile: str | None = None,
    expected_anchor: str | None = None,
    expected_factors: list[str] | None = None,
) -> Assessment:
    """Return a deterministic assessment; malformed or unknown data fails closed."""
    profile = str(receipt.get("workflow_profile", ""))
    factors = receipt.get("factors", [])
    if not isinstance(factors, list) or not all(_nonempty(item) for item in factors):
        raise VerificationReceiptError("factors must be a list of non-empty strings")
    required = tuple(name for name, needed in asdict(evidence_contract(profile, factors)).items() if needed)
    anchor = receipt.get("review_anchor")
    if not _nonempty(anchor):
        raise VerificationReceiptError("review_anchor is required")

    blockers: list[str] = []
    escalations: list[str] = []
    if receipt.get("policy_version") != POLICY_VERSION:
        blockers.append(f"policy_version must be {POLICY_VERSION}")
    if expected_profile and profile != expected_profile:
        blockers.append(f"workflow_profile must match the approved profile {expected_profile}")
    if expected_anchor and anchor != expected_anchor:
        blockers.append("review_anchor does not match the candidate tree")
    if expected_factors is not None and set(factors) != set(expected_factors):
        blockers.append("factors do not match the approved leaf factors")

    actors = receipt.get("actors", {})
    if not isinstance(actors, dict):
        raise VerificationReceiptError("actors must be an object")
    implementation = actors.get("implementation", [])
    if not isinstance(implementation, list) or not all(_nonempty(item) for item in implementation):
        raise VerificationReceiptError("actors.implementation must be a list of non-empty identities")
    implementers = set(implementation)
    technical = actors.get("technical_verifier")
    system = actors.get("system_validator")
    if not _nonempty(technical) or not _nonempty(system):
        blockers.append("technical_verifier and system_validator identities are required")
    elif technical == system or technical in implementers or system in implementers:
        blockers.append("verification actors must be independent from each other and implementation")

    evidence = receipt.get("evidence", {})
    if not isinstance(evidence, dict):
        raise VerificationReceiptError("evidence must be an object")
    for name in required:
        item = evidence.get(name)
        if not isinstance(item, dict):
            blockers.append(f"{name}: required evidence is missing")
            continue
        result = item.get("result")
        if result not in VALID_RESULTS:
            blockers.append(f"{name}: result must be one of {sorted(VALID_RESULTS)}")
            continue
        if item.get("anchor") != anchor:
            blockers.append(f"{name}: evidence anchor does not match the review anchor")
        if result == "pass":
            if not _nonempty(item.get("command")) or not _nonempty(item.get("artifact")):
                blockers.append(f"{name}: passing evidence requires command and artifact")
        elif result in {"fail", "skipped"}:
            blockers.append(f"{name}: required evidence result is {result}")
        elif not _nonempty(item.get("reason")):
            blockers.append(f"{name}: not-applicable requires a reason")
        else:
            escalations.append(f"{name}: justified not-applicable evidence")

    limitations = receipt.get("limitations", [])
    if not isinstance(limitations, list) or not all(_nonempty(item) for item in limitations):
        raise VerificationReceiptError("limitations must be a list of non-empty strings")
    escalations.extend(f"limitation: {item}" for item in limitations)

    if blockers:
        return Assessment("low", "block", required, tuple(blockers), tuple(escalations))
    if escalations:
        return Assessment("medium", "escalate", required, (), tuple(escalations))
    return Assessment("high", "pass", required, (), ())


def load_and_assess(
    path: Path,
    expected_profile: str | None = None,
    expected_anchor: str | None = None,
    expected_factors: list[str] | None = None,
) -> Assessment:
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise VerificationReceiptError(f"cannot read verification receipt: {error}") from error
    if not isinstance(receipt, dict):
        raise VerificationReceiptError("verification receipt must be an object")
    return assess(receipt, expected_profile, expected_anchor, expected_factors)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--profile")
    parser.add_argument("--anchor")
    parser.add_argument("--factor", action="append", dest="factors")
    args = parser.parse_args(argv)
    try:
        result = load_and_assess(args.receipt, args.profile, args.anchor, args.factors)
    except VerificationReceiptError as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    rendered = json.dumps(asdict(result), indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result.action == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
