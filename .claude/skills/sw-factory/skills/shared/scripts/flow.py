"""ELIMS flow automation: approvals, handoffs, leaf resolution, label waves, and acceptance.

Every mutation is planned first and needs ``--apply``. The delivery-gate guard
turns an agent's ``--apply`` into a permission prompt, so an agent can never
approve or accept on its own. In a headless run the prompt is refused.

Commands:

- ``approve <artifact>... [--by NAME] [--apply]``: record a human approval.
  A specification is approved together with its architecture result (one
  "definition approval"). Approved files move from ``draft/`` or ``proposed/``
  to ``approved/`` (``accepted/`` for an ADR).
- ``next [PRD-ID | path]``: print the pending gate or the next command, with
  resolved paths.
- ``leaf <issue>``: resolve the approved plan, PRD, specification,
  architecture result, risk, and branch of a published leaf issue (JSON).
- ``approve-plan <plan> [--apply]``: record the policy approval of a reviewed
  issue plan. The human definition approval of its specification and
  architecture result authorizes it; only the planning runner applies it.
- ``waves [--apply] [--limit N]``: add ``rdy-to-implement`` to open leaves of
  approved, published plans whose dependencies are all closed as completed,
  keeping at most N leaves (``ELIMS_MAX_PARALLEL``, default 1) in delivery.
- ``retry [--apply]``: start the delivery workflow again for a labelled leaf
  whose last delivery stopped for a transient reason (usage limit, API error),
  within the retry budget and after the wait time.
- ``feature-check --tracking N``: succeed only when every leaf of the
  feature-mode plan whose main tracking issue is N is closed as completed.
- ``config [--github-output]``: print the repository and Project from
  ``.github/elims-project.yml``, and whether the current workflow runs in that
  repository.
- ``accept --pr N [--apply]``: after a recorded ``human-accepted`` result, move
  the issue to ``Ready to merge`` and add the ``auto-merge`` label. The merge
  workflow merges after CI passes. For a feature pull request (head
  ``integration/<tracking>-<slug>``), the receipt names the tracking issue and
  every leaf of the plan must have passing Chapter 6 and 7 evidence.
- ``accept-limitations --issue N [--reason TEXT --expect DIGEST --apply]``: show
  the limitations that stopped a verified leaf in Chapter 6, and record the
  human decision to accept exactly those for exactly that code. It commits one
  file to the leaf branch on the remote and does not touch this checkout.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
for import_root in (SCRIPTS, SHARED):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

import redact  # noqa: E402
from merge_readiness import (  # noqa: E402
    GateRecord,
    authenticated_gate,
    automation_identity,
    comment_author,
    comment_pages,
    gate_allowed,
    github_gate_data,
    limitation_decision,
    limitation_decision_problem,
    receipt_digest,
    strict_gates,
    valid_human_acceptance,
)
from workflow_policy import (  # noqa: E402
    DEFAULT_MAX_PARALLEL,
    DEFAULT_TRANSIENT_RETRIES,
    FEATURE_MODE,
    INTEGRATION_PREFIX,
    LEAF_MODE,
    MERGE_LABEL,
    POLICY_VERSION,
    PROTECTED_FILES,
    PROTECTED_ROOTS,
    READY_LABEL,
    TYPE_TO_BRANCH,
    delivery_mode,
    effective_policy,
    feature_acceptance_required,
    human_acceptance_required,
    profile_name,
    risk_label,
)

SKILLS = SCRIPTS.parents[1]
PROJECT_SCRIPT = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"
GH = shutil.which("gh") or "gh"
AUTOPILOT = "ELIMS autopilot"
DELIVERY_MARKER = re.compile(r"<!-- elims-delivery: (\{.*?\}) -->")

STOPWORDS = frozenset({"a", "an", "the", "of", "to", "and", "or", "for", "with", "without", "on", "in", "by", "from"})


class FlowError(Exception):
    """A gate or input problem that stops the command."""


# --------------------------------------------------------------------------- artifacts


def load_validator() -> ModuleType:
    path = SCRIPTS / "validate_workflow.py"
    spec = importlib.util.spec_from_file_location("elims_validate_workflow", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# Exact legacy content at the pre-migration main commit. Never trust a claimed approval date.
# fmt: off
LEGACY = {
    "docs/decisions/accepted/ADR-002-async-record-operations.md":
        "d5f450545ce8db7407b41893ef114b2d58e6ffc190dbcb182091979a919fbad3",
    "docs/decisions/accepted/ADR-003-trusted-runner-and-credential-split.md":
        "13508159a4484f86d1a7c50ce09129936931f36b175d803d392bb7fc8cf13235",
    "docs/product/issues/approved/ISSUE-PLAN-002-async-record-operations.md":
        "39f8ea8b0b4ae8b9d88f92784f613a67cc3849e55e77d9df35d55024e7d0393c",
    "docs/product/issues/approved/ISSUE-PLAN-003-software-factory-v2.md":
        "13133e95011bc1459bc3032b61a31f121e6ca061b51fa5caa87ee2478002010b",
    "docs/product/requirements/approved/PRD-002-async-record-operations.md":
        "2d304753b8f98d900f28be1c6dbedeaf710358c01224eb134695ee4d0922bd87",
    "docs/product/requirements/approved/PRD-003-software-factory-v2.md":
        "b183c79a3829ff020d809ecea27453d58548aa1fa8d8a34b98e83a4db944a7ea",
    "docs/specifications/approved/SPEC-002-async-record-operations.md":
        "efac3ef0196e5f0bc14ed288822676ece613f24431d7c57d82a1311e6841dd03",
    "docs/specifications/approved/SPEC-003-software-factory-v2.md":
        "40fbba7e7a55978e837a00aa1b2bdd6a2a8003eef95233555b869930a89d8e01",
}
# fmt: on


@dataclass
class Artifact:
    path: Path
    meta: dict[str, Any]
    kind: str

    @property
    def ident(self) -> str:
        value = self.meta.get("id")
        return str(value) if value else self.path.stem

    @property
    def status(self) -> str:
        return str(self.meta.get("status") or "")

    @property
    def approved(self) -> bool:
        if self.status not in {"approved", "frozen", "accepted"}:
            return False
        return gate_allowed(self.gate_record(), self.path.name)

    def gate_record(self) -> GateRecord | None:
        try:
            content = self.path.read_bytes()
            root = next(parent.parent for parent in self.path.parents if parent.name == "docs")
            relative = self.path.relative_to(root).as_posix()
            if self.path.resolve() != root.resolve() / relative:
                return None
        except (OSError, StopIteration, ValueError):
            return None
        digest = hashlib.sha256(content).hexdigest()
        if LEGACY.get(relative) == digest:
            return GateRecord("historical", "baseline", 0, "0f6a4a674ff810ce64723924f9cf928903cefa46", digest)
        names = as_list(self.meta.get("approved_by")) + as_list(self.meta.get("decision_makers"))
        if any(automation_identity(str(name)) for name in names):
            return None
        return authenticated_gate(self.meta.get("gate_pr"), path=relative, content=content)


def read_meta(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    validator = load_validator()
    meta: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith((" ", "-")):
            meta[key.strip()] = validator.parse_scalar(value.strip())
    return meta


def classify(path: Path, meta: dict[str, Any]) -> str | None:
    posix = path.as_posix()
    ident = str(meta.get("id", ""))
    if "/requirements/" in posix:
        return "prd"
    if "/specifications/" in posix:
        return "specification"
    if "/decisions/assessments/" in posix:
        return "assessment"
    if "/decisions/" in posix and ident.startswith("ADR-"):
        return "adr"
    if "/product/issues/" in posix and ident.startswith("ISSUE-PLAN-"):
        return "issue-plan"
    return None


def load(path: Path) -> Artifact:
    if not path.is_file():
        raise FlowError(f"{path} does not exist")
    meta = read_meta(path)
    kind = classify(path, meta)
    if kind is None:
        raise FlowError(f"{path} is not a PRD, specification, ADR, assessment, or issue plan")
    return Artifact(path, meta, kind)


def discover(root: Path) -> list[Artifact]:
    patterns = (
        "docs/product/requirements/*/*.md",
        "docs/specifications/*/*.md",
        "docs/decisions/*/*.md",
        "docs/product/issues/*/*.md",
    )
    found = []
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            if path.name == "index.md" or "superseded" in path.parts:
                continue
            meta = read_meta(path)
            kind = classify(path, meta)
            if kind:
                found.append(Artifact(path, meta, kind))
    return found


def as_list(value: Any) -> list[str]:
    if value is None:
        return []
    return [str(item) for item in value] if isinstance(value, list) else [str(value)]


def architecture_for(spec: Artifact, artifacts: list[Artifact]) -> list[Artifact]:
    """Return the ADRs and no-ADR assessments that answer a specification."""
    results = [a for a in artifacts if a.kind == "assessment" and str(a.meta.get("specification")) == spec.ident]
    decisions = set(as_list(spec.meta.get("related_decisions")))
    results += [
        a
        for a in artifacts
        if a.kind == "adr" and (a.ident in decisions or spec.ident in as_list(a.meta.get("related_specifications")))
    ]
    return results


def preferred_architecture(results: list[Artifact]) -> Artifact | None:
    """Prefer the assessment: it covers every architecture question and names the ADRs it adopts."""
    ordered = sorted(results, key=lambda a: (a.kind != "assessment", a.ident))
    return ordered[0] if ordered else None


# --------------------------------------------------------------------------- approve


@dataclass
class Change:
    artifact: Artifact
    fields: dict[str, str]
    destination: Path
    notes: list[str] = field(default_factory=list)


def set_frontmatter(text: str, values: dict[str, str]) -> str:
    head, sep, body = text.partition("\n---\n")
    lines = head.split("\n")
    for key, value in values.items():
        pattern = re.compile(rf"^{re.escape(key)}:.*$")
        index = next((i for i, line in enumerate(lines) if pattern.match(line)), None)
        if index is None:
            lines.append(f"{key}: {value}")
        else:
            lines[index] = f"{key}: {value}"
    return "\n".join(lines) + sep + body


def approved_destination(path: Path, kind: str) -> Path:
    target = {"adr": "accepted"}.get(kind, "approved")
    if path.parent.name in {"draft", "proposed"} and (path.parent.parent / target).is_dir():
        return path.parent.parent / target / path.name
    return path


def plan_approval(
    paths: list[Path], root: Path, by: str, today: str, move: bool = True, gate_pr: int | None = None
) -> list[Change]:
    if gate_pr is not None and (type(gate_pr) is not int or not 1 <= gate_pr < 10**10):
        raise FlowError("invalid approval PR number")
    if (strict_gates() or gate_pr is not None) and automation_identity(by):
        raise FlowError("automation cannot approve a human gate")
    targets = [load(path if path.is_absolute() else root / path) for path in paths]
    artifacts = discover(root)
    by_id = {a.ident: a for a in artifacts}
    target_ids = {a.ident for a in targets}
    changes = []
    for artifact in targets:
        if artifact.approved:
            raise FlowError(f"{artifact.ident} is already {artifact.status}")
        if artifact.kind == "prd" and artifact.status != "draft":
            raise FlowError(f"{artifact.ident} must be a draft before approval, not {artifact.status!r}")
        if artifact.kind != "prd" and artifact.status != "proposed":
            raise FlowError(f"{artifact.ident} must be proposed before approval, not {artifact.status!r}")
        prd_id = artifact.meta.get("related_prd")
        if artifact.kind in {"specification", "adr", "issue-plan"} and prd_id:
            prd = by_id.get(str(prd_id))
            if prd is None or not prd.approved:
                raise FlowError(f"{artifact.ident}: approve {prd_id} first")
        if artifact.kind == "specification":
            answers = architecture_for(artifact, artifacts)
            if not answers:
                raise FlowError(
                    f"{artifact.ident}: run /architecture-shaper first. The specification is approved together "
                    "with its ADR or no-ADR assessment (definition approval)."
                )
            if not any(a.ident in target_ids or a.approved for a in answers):
                names = " ".join(str(a.path.relative_to(root)) for a in answers)
                raise FlowError(f"{artifact.ident}: approve it together with its architecture result: {names}")
        if artifact.kind in {"adr", "assessment"}:
            spec_ids = as_list(artifact.meta.get("related_specifications")) or as_list(
                artifact.meta.get("specification")
            )
            for spec_id in spec_ids:
                spec = by_id.get(spec_id)
                if spec and not spec.approved and spec_id not in target_ids:
                    raise FlowError(f"{artifact.ident}: approve it together with {spec_id} (definition approval)")
        if artifact.kind == "issue-plan" and artifact.meta.get("issue_review") != "pass":
            raise FlowError(f"{artifact.ident}: issue review must pass before approval")

        if artifact.kind == "adr":
            makers = as_list(artifact.meta.get("decision_makers"))
            makers = makers if by in makers else [*makers, by]
            fields = {"status": "accepted", "decision_makers": "[" + ", ".join(makers) + "]"}
        else:
            fields = {"status": "approved", "approved_by": by, "approved_at": today}
            if "updated" in artifact.meta:
                fields["updated"] = today
        if artifact.kind == "issue-plan":
            if automation_identity(by):
                raise FlowError("automation cannot record human plan approval")
            fields["approval_basis"] = "human plan approval after independent review"
        if gate_pr is not None:
            fields["gate_pr"] = str(gate_pr)
        needs_gate = strict_gates() or (artifact.kind == "issue-plan" and plan_needs_owner(artifact))
        if needs_gate and not (gate_pr or artifact.meta.get("gate_pr")):
            raise FlowError("pass --gate-pr with the approval pull request number")
        destination = approved_destination(artifact.path, artifact.kind) if move else artifact.path
        changes.append(Change(artifact, fields, destination))
    return changes


def human_approver(artifact: Artifact) -> str | None:
    """Return the human who approved an artifact, or None for an autopilot or missing approval."""
    if not artifact.approved:
        return None
    names = as_list(artifact.meta.get("approved_by")) or as_list(artifact.meta.get("decision_makers"))
    humans = [name for name in names if name and name not in {"null", AUTOPILOT}]
    return humans[0] if humans else None


def protected_leaves(body: str) -> set[str]:
    """Find explicit protected ownership before any delivery session starts."""
    # The sparse config checkout omits runner modules.
    from runner_gates import protected_path

    return {
        row[0]
        for row in table_rows(body, "Parallel ownership")
        if len(row) > 1
        for entry in row[1].split(",")
        if protected_path(
            entry.strip().strip("`").removesuffix("/**"), PROTECTED_FILES, PROTECTED_ROOTS, project_only=True
        )
    }


def plan_needs_owner(plan: Artifact) -> bool:
    return strict_gates() or bool(protected_leaves(plan.path.read_text(encoding="utf-8")))


def plan_policy_approval(path: Path, root: Path, today: str) -> Change:
    """Plan the policy approval of a reviewed issue plan.

    The human definition approval of the specification and its architecture
    result authorizes the issue plan once the independent product and issue
    reviews pass. The approval names that human decision as its basis.
    """
    plan = load(path if path.is_absolute() else root / path)
    if plan_needs_owner(plan):
        raise FlowError("automated policy approval cannot replace an authenticated owner gate")
    if plan.kind != "issue-plan":
        raise FlowError(f"{plan.ident} is not an issue plan")
    if plan.approved:
        raise FlowError(f"{plan.ident} is already {plan.status}")
    if plan.status != "proposed":
        raise FlowError(f"{plan.ident} must be proposed before approval, not {plan.status!r}")
    if plan.meta.get("issue_review") != "pass":
        raise FlowError(f"{plan.ident}: issue review must pass before approval")
    if plan.meta.get("product_review") != "pass":
        raise FlowError(f"{plan.ident}: product review must pass before approval")
    artifacts = discover(root)
    by_id = {a.ident: a for a in artifacts}
    prd = by_id.get(str(plan.meta.get("related_prd")))
    if prd is None or human_approver(prd) is None:
        raise FlowError(f"{plan.ident}: the PRD needs a human approval first")
    spec_ids = as_list(plan.meta.get("related_specifications"))
    if not spec_ids:
        raise FlowError(f"{plan.ident}: no related specification")
    basis = []
    for spec_id in spec_ids:
        spec = by_id.get(spec_id)
        if spec is None or human_approver(spec) is None:
            raise FlowError(f"{plan.ident}: {spec_id} needs a human definition approval first")
        answers = architecture_for(spec, artifacts)
        if not answers or not all(a.approved for a in answers):
            raise FlowError(f"{plan.ident}: the architecture result of {spec_id} is not approved")
        when = spec.meta.get("approved_at") or "unknown date"
        basis.append(f"definition approval of {spec_id} by {human_approver(spec)} on {when}")
    fields = {
        "status": "approved",
        "approved_by": AUTOPILOT,
        "approved_at": today,
        "approval_basis": '"' + "; ".join(basis) + '"',
        "delivery_mode": delivery_mode(plan.meta.get("delivery_mode")),
    }
    if "updated" in plan.meta:
        fields["updated"] = today
    return Change(plan, fields, approved_destination(plan.path, plan.kind))


def references(root: Path, old: Path) -> list[Path]:
    relative = old.relative_to(root).as_posix()
    hits = []
    for folder in ("docs", ".claude", "packages", "backend", "frontend"):
        for path in (root / folder).rglob("*.md"):
            if path != old and relative in path.read_text(encoding="utf-8", errors="ignore"):
                hits.append(path)
    return hits


def apply_approval(changes: list[Change], root: Path) -> list[str]:
    log = []
    for change in changes:
        source = change.artifact.path
        source.write_text(
            set_frontmatter(source.read_text(encoding="utf-8"), change.fields), encoding="utf-8", newline="\n"
        )
        log.append(f"approved {change.artifact.ident}: {', '.join(f'{k}={v}' for k, v in change.fields.items())}")
        if change.destination != source:
            old_rel = source.relative_to(root).as_posix()
            new_rel = change.destination.relative_to(root).as_posix()
            moved = subprocess.run(  # noqa: S603 - fixed git command
                ["git", "mv", old_rel, new_rel],  # noqa: S607
                cwd=root,
                capture_output=True,
                check=False,
            )
            if moved.returncode != 0:
                source.rename(change.destination)
            for path in references(root, source):
                path.write_text(
                    path.read_text(encoding="utf-8").replace(old_rel, new_rel), encoding="utf-8", newline="\n"
                )
                log.append(f"updated reference in {path.relative_to(root).as_posix()}")
            log.append(f"moved {old_rel} -> {new_rel}")
    return log


# --------------------------------------------------------------------------- next


@dataclass
class Step:
    gate: str | None
    command: str


def rel(root: Path, artifact: Artifact) -> str:
    return artifact.path.relative_to(root).as_posix()


def next_step(root: Path, target: str | None = None) -> Step:
    artifacts = discover(root)
    prds = [a for a in artifacts if a.kind == "prd"]
    if target:
        prd = next((a for a in prds if target in {a.ident, rel(root, a), str(a.path)}), None)
        if prd is None:
            raise FlowError(f"no PRD matches {target}")
    else:
        if not prds:
            return Step(None, "/idea-shaper <idea>")
        prd = max(prds, key=lambda a: (str(a.meta.get("updated") or a.meta.get("created") or ""), a.ident))

    if not prd.approved:
        return Step("PRD approval", f"/approve {rel(root, prd)}")
    specs = [a for a in artifacts if a.kind == "specification" and str(a.meta.get("related_prd")) == prd.ident]
    if not specs:
        return Step(None, f"/specification-shaper {rel(root, prd)}")
    spec = max(specs, key=lambda a: (a.approved, str(a.meta.get("updated") or ""), a.ident))
    architecture = preferred_architecture(architecture_for(spec, artifacts))
    if architecture is None:
        return Step(None, f"/architecture-shaper {rel(root, prd)} {rel(root, spec)}")
    pending = [a for a in (spec, *architecture_for(spec, artifacts)) if not a.approved]
    if pending:
        return Step("definition approval", "/approve " + " ".join(rel(root, a) for a in pending))

    plan = plan_for(root, prd, spec, artifacts)
    automatic = (
        "Automatic: the ELIMS planning workflow reviews, plans, and publishes the package when it reaches "
        f"main. Start it by hand: gh workflow run elims-planning.yml -f prd={prd.ident}"
    )
    if plan is None or plan.meta.get("issue_review") != "pass":
        return Step(None, automatic)
    if not plan.approved and plan_needs_owner(plan):
        return Step(
            "owner plan approval", f"Obtain an authenticated owner review of {rel(root, plan)} on its approval PR"
        )
    if not plan.approved:
        return Step(None, f"{automatic}. The runner records the plan approval: flow.py approve-plan {rel(root, plan)}")
    if not published(plan):
        return Step(None, automatic)
    return Step(
        None,
        "Leaves run on their own: labelled leaves start the delivery workflow, and the label-wave "
        "workflow labels the next leaves when their dependencies close. Run one locally with /deliver <issue>.",
    )


def plan_for(root: Path, prd: Artifact, spec: Artifact, artifacts: list[Artifact] | None = None) -> Artifact | None:
    """Return the newest issue plan of a PRD and specification."""
    artifacts = artifacts if artifacts is not None else discover(root)
    plans = [a for a in artifacts if a.kind == "issue-plan" and str(a.meta.get("related_prd")) == prd.ident]
    plans = [p for p in plans if spec.ident in as_list(p.meta.get("related_specifications"))]
    return max(plans, key=lambda a: (a.approved, str(a.meta.get("updated") or ""), a.ident)) if plans else None


@dataclass
class PlanningTarget:
    prd: Artifact
    spec: Artifact
    architecture: Artifact
    plan: Artifact | None
    stage: str


def planning_targets(root: Path) -> list[PlanningTarget]:
    """Return every product package whose definition is approved and whose plan is not published.

    ``stage`` is ``shape`` (product review, issue shaping, and issue review),
    ``approve`` (policy approval of the reviewed plan), or ``publish``.
    """
    artifacts = discover(root)
    targets = []
    for prd in (a for a in artifacts if a.kind == "prd" and a.approved):
        specs = [a for a in artifacts if a.kind == "specification" and str(a.meta.get("related_prd")) == prd.ident]
        for spec in (s for s in specs if s.approved):
            answers = architecture_for(spec, artifacts)
            architecture = preferred_architecture(answers)
            if architecture is None or not all(a.approved for a in answers):
                continue
            plan = plan_for(root, prd, spec, artifacts)
            if plan is not None and plan.approved and published(plan):
                continue
            if plan is None or plan.meta.get("issue_review") != "pass":
                stage = "shape"
            elif not plan.approved:
                stage = "approve"
            else:
                stage = "publish"
            targets.append(PlanningTarget(prd, spec, architecture, plan, stage))
    return targets


# --------------------------------------------------------------------------- leaf and waves


def gh_json(*args: str) -> Any:
    result = subprocess.run([GH, *args], capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise FlowError(result.stderr.strip() or f"gh {' '.join(args)} failed")
    return json.loads(result.stdout)


def table_rows(body: str, heading: str) -> list[list[str]]:
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", body, re.DOTALL | re.MULTILINE)
    rows = []
    for line in (match.group(1) if match else "").splitlines():
        if line.startswith("|") and not re.match(r"^\|\s*-", line):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows[1:]


def expand_ids(text: str) -> list[str]:
    ids: list[str] = []
    for start, end in re.findall(r"ISSUE-(\d+)\s+to\s+ISSUE-(\d+)", text):
        width = len(start)
        ids += [f"ISSUE-{n:0{width}d}" for n in range(int(start), int(end) + 1)]
    text = re.sub(r"ISSUE-\d+\s+to\s+ISSUE-\d+", "", text)
    return ids + re.findall(r"ISSUE-\d+", text)


@dataclass
class PlanGraph:
    plan: Artifact
    numbers: dict[str, int]
    tracking: set[str]
    depends: dict[str, list[str]]
    ownership: dict[str, set[str]]


def publication_path(path: Path) -> Path:
    return path.with_suffix(".publication.json")


def publication_mapping(plan: Artifact) -> tuple[dict[str, int], set[str]] | None:
    """Read verified issue numbers without changing the bytes covered by the owner gate."""
    path = publication_path(plan.path)
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file() or plan.meta.get("github_publication") != "pending":
        raise FlowError(f"{plan.ident}: unsafe or ambiguous publication record")
    from afk_planning import publication_drafts

    try:
        raw = path.read_bytes()
        data = json.loads(raw)
        if not isinstance(data, dict) or raw != (json.dumps(data, indent=2, sort_keys=True) + "\n").encode():
            raise ValueError
        if set(data) != {"plan", "sha256", "repository", "numbers"} or data["plan"] != plan.ident:
            raise ValueError
        if data["sha256"] != hashlib.sha256(plan.path.read_bytes()).hexdigest():
            raise ValueError
        repo = data["repository"]
        expected = os.environ.get("GITHUB_REPOSITORY") or os.environ.get("GH_REPO")
        if not isinstance(repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError
        if any(value and value != repo for value in (expected, plan.meta.get("github_repository"))):
            raise ValueError
        drafts = publication_drafts(plan.path.read_text(encoding="utf-8"), plan.ident)
        numbers = data["numbers"]
        if not isinstance(numbers, dict) or set(numbers) != {draft.identifier for draft in drafts}:
            raise ValueError
        if any(type(number) is not int or number < 1 for number in numbers.values()):
            raise ValueError
        if len(set(numbers.values())) != len(numbers):
            raise ValueError
        return numbers, {draft.identifier for draft in drafts if "type:tracking" in draft.labels}
    except (ValueError, TypeError, RecursionError, OSError) as error:
        raise FlowError(f"{plan.ident}: invalid or stale publication record") from error


def published(plan: Artifact) -> bool:
    return publication_mapping(plan) is not None or plan.meta.get("github_publication") == "published"


def plan_graph(plan: Artifact) -> PlanGraph:
    body = plan.path.read_text(encoding="utf-8")
    numbers, tracking = {}, set()
    for row in table_rows(body, "GitHub publication"):
        found = re.match(r"#(\d+)", row[1]) if len(row) > 1 else None
        if found:
            numbers[row[0]] = int(found.group(1))
            if len(row) > 4 and "type:tracking" in row[4]:
                tracking.add(row[0])
    mapping = publication_mapping(plan)
    if mapping is not None:
        if numbers:
            raise FlowError("conflicting publication records")
        numbers, tracking = mapping
    depends = {row[0]: expand_ids(row[1]) for row in table_rows(body, "Dependency order") if len(row) > 1}
    ownership = {
        row[0]: {item.strip().lower() for item in row[1].split(",") if item.strip()}
        for row in table_rows(body, "Parallel ownership")
        if len(row) > 1
    }
    return PlanGraph(plan, numbers, tracking, depends, ownership)


def published_plans(root: Path) -> list[PlanGraph]:
    return [plan_graph(a) for a in discover(root) if a.kind == "issue-plan" and a.approved and published(a)]


def slug(title: str) -> str:
    words = re.findall(r"[a-z0-9]+", re.sub(r"^\[[^\]]*\]", "", title).lower())
    kept = [word for word in words if word not in STOPWORDS][:4]
    return "-".join(kept) or "change"


def resolve_leaf(root: Path, number: int, issue: dict[str, Any] | None = None) -> dict[str, Any]:
    graph = next((g for g in published_plans(root) if number in g.numbers.values()), None)
    if graph is None:
        raise FlowError(f"#{number} is not a leaf of an approved, published issue plan")
    local_id = next(key for key, value in graph.numbers.items() if value == number)
    if local_id in graph.tracking:
        raise FlowError(f"#{number} ({local_id}) is a tracking issue, not a leaf")
    artifacts = discover(root)
    by_id = {a.ident: a for a in artifacts}
    prd = by_id.get(str(graph.plan.meta.get("related_prd")))
    specs = [by_id[s] for s in as_list(graph.plan.meta.get("related_specifications")) if s in by_id]
    if prd is None or not specs:
        raise FlowError(f"{graph.plan.ident}: cannot find its PRD or specification")
    architecture = preferred_architecture(architecture_for(specs[0], artifacts))
    if architecture is None:
        raise FlowError(f"{specs[0].ident}: no architecture result")

    issue = issue or gh_json("issue", "view", str(number), "--json", "number,title,url,state,labels,body")
    if publication_path(graph.plan.path).is_file():
        verify_issue_marker(local_id, str(issue.get("body") or ""))
    labels = [label["name"] for label in issue.get("labels", [])]
    type_label = next((label.split(":", 1)[1] for label in labels if label.startswith("type:")), "feature")
    risk = risk_label(labels).removeprefix("risk:")
    profile = profile_name(labels)
    retry_match = re.search(r"^- \*\*Retry budget:\*\*\s*(\d+)\s*$", str(issue.get("body") or ""), re.MULTILINE)
    retry_budget = int(retry_match.group(1)) if retry_match else 3
    factors_match = re.search(r"^- \*\*Change factors:\*\*\s*(.+?)\s*$", str(issue.get("body") or ""), re.MULTILINE)
    change_factors = (
        [item.strip().strip("`") for item in factors_match.group(1).split(",") if item.strip()] if factors_match else []
    )
    # Issue metadata can add requirements, but cannot lower the trusted plan.
    body = graph.plan.path.read_text(encoding="utf-8")
    sections = re.findall(rf"^### {re.escape(local_id)}:[^\n]*\n(.*?)(?=^#|\Z)", body, re.M | re.S)
    for section in sections:
        for value in re.findall(r"^- \*\*Risk:\*\*[ \t]*(.+)$", section, re.M):
            declared = value.strip().strip("`").removeprefix("risk:")
            if declared not in {"low", "medium", "high", "critical"}:
                raise FlowError("invalid risk in approved plan")
            risk = risk_label([f"risk:{risk}", f"risk:{declared}"]).removeprefix("risk:")
        for entry in re.findall(r"^- \*\*Change factors:\*\*[ \t]*(.+)$", section, re.M):
            change_factors.extend(item.strip().strip("`") for item in entry.split(","))
        for entry in re.findall(r"^- \*\*Workflow profile:\*\*[ \t]*(.+)$", section, re.M):
            profile = profile_name([f"workflow:{profile}", "workflow:" + entry.strip().strip("`")])
    profile, change_factors = effective_policy(profile, change_factors, [])
    if retry_budget < 1:
        raise FlowError(f"#{number}: retry budget must be at least 1")
    scope_match = re.match(r"\[([a-z]+)\]", issue["title"])
    scope = scope_match.group(1) if scope_match else "repository"
    branch_type = TYPE_TO_BRANCH.get(type_label, "feat")
    mode = plan_mode(graph.plan)
    if strict_gates() and not all(a.approved for a in (prd, *specs, architecture)):
        raise FlowError("authenticated approval missing for the delivery definition")
    return {
        "issue": number,
        "local_id": local_id,
        "url": issue["url"],
        "title": issue["title"],
        "state": issue.get("state"),
        "ready": READY_LABEL in labels,
        "risk": risk,
        "workflow_profile": profile,
        "policy_version": POLICY_VERSION,
        "retry_budget": retry_budget,
        "change_factors": change_factors,
        "scope": scope,
        "type": branch_type,
        "branch": f"{branch_type}/{number}-{scope}-{slug(issue['title'])}"[:60].rstrip("-"),
        "plan": rel(root, graph.plan),
        "prd": rel(root, prd),
        "specification": rel(root, specs[0]),
        "architecture": rel(root, architecture),
        "delivery_mode": mode,
        "tracking_issue": tracking_number(graph),
        "integration_branch": integration_branch(graph) if mode == FEATURE_MODE else None,
    }


def plan_mode(plan: Artifact) -> str:
    try:
        return str(delivery_mode(plan.meta.get("delivery_mode")))
    except ValueError as error:
        raise FlowError(f"{plan.ident}: {error}") from error


def tracking_number(graph: PlanGraph) -> int | None:
    """Return the main tracking issue: the plan identifier's row, else the only tracking issue."""
    if graph.plan.ident in graph.numbers:
        return graph.numbers[graph.plan.ident]
    tracking = sorted(graph.numbers[local_id] for local_id in graph.tracking if local_id in graph.numbers)
    return tracking[0] if len(tracking) == 1 else None


def integration_branch(graph: PlanGraph) -> str:
    """Return the integration branch of a feature-mode plan: ``integration/<tracking>-<slug>``."""
    tracking = tracking_number(graph)
    if tracking is None:
        raise FlowError(
            f"{graph.plan.ident}: the GitHub publication table has no main tracking issue, so feature mode "
            "cannot name its integration branch"
        )
    title = str(graph.plan.meta.get("title") or graph.plan.ident)
    return f"{INTEGRATION_PREFIX}/{tracking}-{slug(title)}"[:60].rstrip("-")


def plan_by_tracking(root: Path, tracking: int) -> PlanGraph | None:
    return next((g for g in published_plans(root) if tracking_number(g) == tracking), None)


def plan_of_issue(root: Path, number: int) -> PlanGraph | None:
    return next((g for g in published_plans(root) if number in g.numbers.values()), None)


def leaf_numbers(graph: PlanGraph) -> list[int]:
    return sorted(n for local_id, n in graph.numbers.items() if local_id not in graph.tracking)


def eligible_wave(graph: PlanGraph, states: dict[int, dict[str, Any]]) -> list[int]:
    """Return dependency-ready leaves with non-overlapping exclusive ownership."""
    candidates: list[tuple[int, set[str]]] = []
    for local_id, number in graph.numbers.items():
        if local_id in graph.tracking:
            continue
        state = states.get(number, {})
        if state.get("state") != "OPEN" or READY_LABEL in state.get("labels", []):
            continue
        deps = [graph.numbers[d] for d in graph.depends.get(local_id, []) if d in graph.numbers]
        if all(states.get(dep, {}).get("done") for dep in deps):
            resources = graph.ownership.get(local_id) or {"unknown"}
            candidates.append((number, resources))

    eligible = []
    claimed: set[str] = set()
    for number, resources in sorted(candidates):
        if eligible and ("unknown" in resources or "unknown" in claimed):
            continue
        if claimed & resources:
            continue
        eligible.append(number)
        claimed.update(resources)
    return eligible


def max_parallel(value: int | None = None) -> int:
    if value is not None:
        return max(0, value)
    raw = os.environ.get("ELIMS_MAX_PARALLEL", "").strip()
    return max(0, int(raw)) if raw.isdigit() else DEFAULT_MAX_PARALLEL


def on_hold(graph: PlanGraph) -> bool:
    """Return whether the owner put the plan's delivery on hold."""
    return getattr(graph.plan, "meta", {}).get("delivery_hold") is True


def plan_waves(graphs: list[PlanGraph], states: dict[int, dict[str, Any]], limit: int) -> list[tuple[str, int]]:
    """Return the leaves to label now: dependency-ready leaves up to the parallel limit.

    Open labelled leaves hold slots unless a trusted merge failure and Blocked status agree.
    Plans are served in order, so an older plan finishes before a newer one starts.
    A plan whose front matter sets ``delivery_hold: true`` is skipped: none of its
    leaves is labeled, and its leaves do not count against the limit.
    """
    graphs = [graph for graph in graphs if not on_hold(graph)]
    active = sum(
        1
        for graph in graphs
        for number in leaf_numbers(graph)
        if states.get(number, {}).get("state") == "OPEN"
        and READY_LABEL in states.get(number, {}).get("labels", [])
        and not states[number].get("merge_blocked")
    )
    room = max(0, limit - active)
    planned: list[tuple[str, int]] = []
    for graph in graphs:
        for number in eligible_wave(graph, states):
            if len(planned) >= room:
                return planned
            planned.append((graph.plan.ident, number))
    return planned


def verify_issue_marker(local_id: str, body: str) -> None:
    if re.findall(r"<!-- elims-issue-id: ([A-Za-z0-9-]+) -->", body) != [local_id]:
        raise FlowError(f"{local_id}: GitHub issue does not match its publication record")


def issue_states(numbers: list[int]) -> dict[int, dict[str, Any]]:
    states = {}
    for number in numbers:
        data = gh_json("issue", "view", str(number), "--json", "state,stateReason,labels,body")
        states[number] = {
            "body": data.get("body") or "",
            "state": data["state"],
            "done": data["state"] == "CLOSED" and data.get("stateReason") == "COMPLETED",
            "labels": [label["name"] for label in data["labels"]],
        }
    return states


# --------------------------------------------------------------------------- retry


def delivery_notes(comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the delivery-runner notes found in issue comments, oldest first."""
    notes = []
    for comment in comments:
        if not comment_author(comment, allow_automation=True):
            continue
        for match in DELIVERY_MARKER.finditer(str(comment.get("body") or "")):
            try:
                note = json.loads(match.group(1))
            except json.JSONDecodeError:
                continue
            if isinstance(note, dict):
                notes.append(note)
    return notes


RETRY_STALE_MINUTES = 360


def note_age(note: dict[str, Any], now: dt.datetime) -> dt.timedelta | None:
    try:
        at = dt.datetime.fromisoformat(str(note.get("at")))
    except ValueError:
        return None
    return now - (at if at.tzinfo else at.replace(tzinfo=dt.UTC))


def retry_decision(notes: list[dict[str, Any]], now: dt.datetime, wait_minutes: int, budget: int) -> str:
    """Return ``retry``, ``wait``, ``started``, ``exhausted``, or ``none`` for the delivery notes of a leaf.

    A ``retrying`` note marks a restart that is queued or running, so the next
    scheduler run does not start it twice; after six hours without a new note
    the restart counts as lost and may start again.
    """
    if not notes:
        return "none"
    last = notes[-1]
    if last.get("class") == "retrying":
        age = note_age(last, now)
        stale = age is not None and age >= dt.timedelta(minutes=RETRY_STALE_MINUTES)
        if not stale:
            return "started"
        last = next((n for n in reversed(notes) if n.get("class") != "retrying"), {})
    retryable = ("transient", "cancelled", "max-turns", "timeout")
    kind = last.get("class")
    if kind not in retryable:
        return "none"
    stops = []
    dispatches = 0
    for note in reversed(notes):
        state = note.get("class")
        if state == "retrying":
            dispatches += 1
            continue
        if state not in retryable:
            break
        stops.append(state)
    if max(len(stops) - 1, dispatches) >= budget:
        return "exhausted"
    if kind in ("timeout", "max-turns") and (stops.count(kind) > 1 or notes[-1].get("class") == "retrying"):
        return "exhausted"
    age = note_age(last, now)
    return "retry" if age is None or age >= dt.timedelta(minutes=wait_minutes) else "wait"


def issue_comments(repo: str, number: int) -> list[dict[str, Any]]:
    return comment_pages(gh_json("api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100"))


# --------------------------------------------------------------------------- accept


CONFIG_FILE = Path(".github") / "elims-project.yml"


@dataclass(frozen=True)
class ProjectConfig:
    repository: str
    owner: str
    number: int

    def enabled_for(self, repository: str | None) -> bool:
        """Return whether a workflow running in ``repository`` belongs to this configuration."""
        return bool(repository) and str(repository).lower() == self.repository.lower()


def read_project_config(root: Path) -> ProjectConfig:
    """Read the repository and GitHub Project from ``.github/elims-project.yml``.

    The parser uses the standard library only, so workflows can call it before
    any dependency is installed. It reads the top-level ``repository`` key and
    the ``owner`` and ``number`` keys directly under ``project``.
    """
    path = root / CONFIG_FILE
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise FlowError(f"cannot read {CONFIG_FILE.as_posix()}: {error}") from error
    values: dict[str, str] = {}
    section = ""
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, sep, value = line.strip().partition(":")
        if not sep:
            continue
        value = value.split(" #", 1)[0].strip().strip("'\"")
        if indent == 0:
            section = key
            if key == "repository":
                values["repository"] = value
        elif indent == 2 and section == "project" and key in {"owner", "number"}:
            values[key] = value
    repository, owner, number = values.get("repository", ""), values.get("owner", ""), values.get("number", "")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository) or not owner or not number.isdigit():
        raise FlowError(
            f"{CONFIG_FILE.as_posix()} needs `repository: owner/name`, `project.owner`, and `project.number`"
        )
    return ProjectConfig(repository, owner, int(number))


def project_config(root: Path) -> tuple[str, int, str]:
    config = read_project_config(root)
    return config.owner, config.number, config.repository


def merge_status(root: Path, issue: int, block: bool = False) -> str:
    owner, project, repo = project_config(root)
    helper = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"
    command = [
        sys.executable,
        str(helper),
        "--owner",
        owner,
        "--project",
        str(project),
        "--url",
        f"https://github.com/{repo}/issues/{issue}",
    ]
    if block:
        command += ["--from-status", "Ready to merge", "--to", "Blocked", "--apply"]
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode:
        raise FlowError("Project status request failed")
    return str(json.loads(result.stdout).get("current", ""))


def mark_merge_blocks(root: Path, states: dict[int, dict[str, Any]]) -> None:
    for issue, state in states.items():
        if state["state"] != "OPEN" or READY_LABEL not in state["labels"]:
            continue
        notes = delivery_notes(issue_comments(project_config(root)[2], issue))
        if notes and notes[-1].get("class") in {"integration-failure", "merge-conflict"}:
            state["merge_blocked"] = merge_status(root, issue) == "Blocked"


def integration_merge(root: Path, args: argparse.Namespace) -> None:
    _, _, repo = project_config(root)
    if (
        args.issue < 1
        or args.pr < 1
        or not re.fullmatch(r"integration/[0-9]+-[a-z0-9-]+", args.base)
        or not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (args.head, args.base_sha))
    ):
        raise FlowError("invalid integration merge inputs")
    endpoint = f"repos/{repo}/pulls/{args.pr}"
    head, base = args.head, args.base_sha
    updated = False
    waiting = False
    failure = "integration-failure"
    if not args.apply:
        print(redact.text(f"planned: check CI and squash PR #{args.pr} into {args.base}"))
        return
    try:
        for _ in range(70):
            pr = gh_json("api", endpoint)
            source = pr["head"]
            if (
                pr["base"]["ref"] != args.base
                or source["repo"]["full_name"] != repo
                or not re.fullmatch(rf"[a-z]+/{args.issue}-.+", source["ref"])
            ):
                break
            if pr["merged"] and source["sha"] == head:
                return
            if pr["state"] != "open" or pr["draft"] or MERGE_LABEL not in {label["name"] for label in pr["labels"]}:
                break
            if pr.get("mergeable") is False:
                failure = "merge-conflict"
                break
            if waiting:
                if pr["base"]["sha"] != base:
                    break
                if source["sha"] == head:
                    time.sleep(30)
                    continue
                candidate = source["sha"]
                if not re.fullmatch("[0-9a-f]{40}", candidate):
                    break
                commit = gh_json("api", f"repos/{repo}/commits/{candidate}")
                if [parent["sha"] for parent in commit["parents"]] != [head, base]:
                    break
                head = candidate
                waiting = False
            if source["sha"] != head:
                break
            if pr["base"]["sha"] != base:
                if updated or merge_status(root, args.issue) != "Ready to merge":
                    break
                base = pr["base"]["sha"]
                gh_json("api", endpoint + "/update-branch", "--method", "PUT", "-f", f"expected_head_sha={head}")
                updated = waiting = True
                time.sleep(5)
                continue
            runs = gh_json(
                "api",
                f"repos/{repo}/actions/workflows/ci.yml/runs",
                "--method",
                "GET",
                "-f",
                "event=pull_request",
                "-f",
                f"head_sha={head}",
                "-f",
                "per_page=1",
            )["workflow_runs"]
            if not runs or runs[0]["status"] != "completed":
                time.sleep(30)
                continue
            if runs[0]["conclusion"] != "success" or merge_status(root, args.issue) != "Ready to merge":
                break
            try:
                result = gh_json(
                    "api", endpoint + "/merge", "--method", "PUT", "-f", "merge_method=squash", "-f", f"sha={head}"
                )
                if result.get("merged") is True:
                    return
            except FlowError:
                pass
            latest = gh_json("api", endpoint)
            if latest["merged"] and latest["head"]["sha"] == head:
                return
            if latest.get("mergeable") is False:
                failure = "merge-conflict"
                break
            if updated or latest["base"]["sha"] == base:
                break
    except (FlowError, OSError, ValueError, TypeError, KeyError):
        pass
    marker = {"class": failure, "at": dt.datetime.now(dt.UTC).isoformat(), "pr": args.pr}
    body = (
        f"Integration merge stopped for PR #{args.pr} ({failure}). "
        f"Review the branch and CI before retrying.\n\n<!-- elims-delivery: {json.dumps(marker)} -->"
    )
    try:
        gh_json("api", f"repos/{repo}/issues/{args.issue}/comments", "--method", "POST", "-f", f"body={body}")
    finally:
        merge_status(root, args.issue, block=True)
    raise FlowError(failure)


def recorded_acceptance(root: Path, issue: int, commit: str, *, pr: int | None = None) -> Path | None:
    directory = root / "docs" / "product" / "traceability"
    for path in sorted(directory.glob(f"ISSUE-{issue}-acceptance.json")):
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        valid, _ = valid_human_acceptance(receipt, issue, commit, pr=pr)
        if valid:
            return path
    return None


def passing_evidence(directory: Path, issue: int) -> None:
    try:
        verification = json.loads((directory / f"ISSUE-{issue}-ch06-assessment.json").read_text())
        documentation = json.loads((directory / f"ISSUE-{issue}-ch07-assessment.json").read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise FlowError(f"missing or malformed merge-readiness evidence for #{issue}: {error}") from error
    if verification.get("confidence") == "medium" and verification.get("action") == "escalate":
        try:
            receipt = json.loads((directory / f"ISSUE-{issue}-ch06.json").read_text(encoding="utf-8"))
            decision = json.loads((directory / f"ISSUE-{issue}-limitations.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise FlowError(f"#{issue}: Chapter 6 limitations have no readable human decision: {error}") from error
        problem = limitation_decision_problem(decision, issue, receipt, verification.get("escalations") or [])
        if problem:
            raise FlowError(f"#{issue}: Chapter 6 limitations are not accepted: {problem}")
    elif verification.get("confidence") != "high" or verification.get("action") != "pass":
        raise FlowError(f"#{issue}: Chapter 6 evidence is not high/pass")
    if documentation.get("action") != "pass":
        raise FlowError(f"#{issue}: Chapter 7 evidence is not pass")


def check_assessments(issue: int, head: str, *, repo: str | None = None) -> None:
    """Read only bounded JSON data from the exact candidate, never candidate code."""
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise FlowError("invalid candidate commit")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for suffix in ("ch06-assessment", "ch07-assessment", "ch06", "limitations"):
            name = f"ISSUE-{issue}-{suffix}.json"
            endpoint = f"contents/docs/product/traceability/{name}?ref={head}"
            # Local acceptance uses the configured repository, independent of shell defaults.
            blob = (
                github_gate_data(endpoint)
                if repo is None
                else gh_json("api", "--hostname", "github.com", f"repos/{repo}/{endpoint}")
            )
            if blob.get("type") != "file" or blob.get("encoding") != "base64":
                raise FlowError("missing candidate evidence")
            data = base64.b64decode(blob["content"])
            if len(data) > 1024 * 1024:
                raise FlowError("oversized candidate evidence")
            (directory / name).write_bytes(data)
            if suffix == "ch07-assessment":
                verification = json.loads((directory / f"ISSUE-{issue}-ch06-assessment.json").read_bytes())
                if verification.get("action") != "escalate":
                    break
        passing_evidence(directory, issue)


def verify_merged_leaves(branch: str, numbers: list[int], head: str) -> None:
    """A closed issue alone is not evidence of a merge into the feature."""
    repo = os.environ.get("GITHUB_REPOSITORY") or os.environ.get("GH_REPO")
    if not repo or not numbers:
        raise FlowError("cannot verify merged leaves")
    pages = gh_json("api", "--paginate", "--slurp", f"repos/{repo}/pulls?state=closed&base={branch}&per_page=100")
    pulls = [
        p
        for page in pages
        for p in page
        if p.get("merged_at") and p["base"]["ref"] == branch and (p["head"].get("repo") or {}).get("full_name") == repo
    ]
    for number in numbers:
        for pull in pulls:
            if not re.fullmatch(rf"[a-z]+/{number}-.+", pull["head"]["ref"]):
                continue
            merged = pull["merge_commit_sha"]
            if not re.fullmatch("[0-9a-f]{40}", merged):
                continue
            if github_gate_data(f"compare/{merged}...{head}")["status"] in {"ahead", "identical"}:
                break
        else:
            raise FlowError(f"no merged leaf PR in feature history for #{number}")
        check_assessments(number, head)


def policy_paths(files: list[dict[str, Any]], issues: list[int], head: str) -> list[str]:
    import learn

    allowed = {learn.observation_path(number) for number in issues}
    paths = []
    regular = None
    for item in files:
        path = item["filename"]
        if item.get("previous_filename"):
            paths.append(item["previous_filename"])
        elif path in allowed and item.get("status") == "added":
            if regular is None:
                tree = github_gate_data(f"git/trees/{head}?recursive=1")
                regular = (
                    {}
                    if tree["truncated"]
                    else {entry["path"]: entry["sha"] for entry in tree["tree"] if entry["mode"] == "100644"}
                )
            if regular.get(path) != item["sha"]:
                paths.append(path)
                continue
            blob = github_gate_data(f"contents/{path}?ref={head}")
            if (
                blob.get("type") == "file"
                and blob.get("encoding") == "base64"
                and blob.get("sha") == item["sha"]
                and learn.canonical_observations(base64.b64decode(blob["content"]))
            ):
                continue
        paths.append(path)
    return paths


def merge_check(root: Path, pr: int, issue: int, head: str) -> None:
    """Recompute final acceptance from trusted policy and an exhaustive GitHub diff."""
    _, _, repo = project_config(root)
    if repo != os.environ.get("GITHUB_REPOSITORY") or not re.fullmatch("[0-9a-f]{40}", head):
        raise FlowError("invalid repository or head")
    endpoint = f"pulls/{pr}"
    pull = github_gate_data(endpoint)
    source = pull["head"]
    if (
        source["sha"] != head
        or source["repo"]["full_name"] != repo
        or pull["base"]["ref"] != "main"
        or pull["state"] != "open"
        or pull["draft"]
        or not re.fullmatch(rf"[a-z]+/{issue}-.+", source["ref"])
    ):
        raise FlowError("unexpected pull request head or target")
    files = github_gate_data(endpoint + "/files")
    if not files or len(files) != pull["changed_files"]:
        raise FlowError("incomplete candidate diff")
    if source["ref"].startswith("integration/"):
        from afk_feature import package_factors

        graph = plan_by_tracking(root, issue)
        if graph is None or plan_mode(graph.plan) != FEATURE_MODE or integration_branch(graph) != source["ref"]:
            raise FlowError("unexpected feature")
        numbers = leaf_numbers(graph)
        verify_merged_leaves(source["ref"], numbers, head)
        leaves = [resolve_leaf(root, n) for n in numbers]
        paths = policy_paths(files, numbers, head)
        profile, factors = effective_policy(*package_factors(root, graph.plan), paths)
        required = feature_acceptance_required(
            profile,
            factors,
            [({f"risk:{leaf['risk']}"}, leaf["workflow_profile"], leaf["change_factors"]) for leaf in leaves],
        )
    else:
        leaf = resolve_leaf(root, issue)
        if leaf["delivery_mode"] != LEAF_MODE:
            raise FlowError("feature leaves must target their integration branch")
        check_assessments(issue, head)
        paths = policy_paths(files, [issue], head)
        profile, factors = effective_policy(leaf["workflow_profile"], leaf["change_factors"], paths)
        required = human_acceptance_required({f"risk:{leaf['risk']}"}, profile, factors)
    if required:
        # A receipt naming the head cannot be added to that commit without changing its SHA.
        marker = "<!-- elims-acceptance -->"
        receipt = None
        for comment in reversed(issue_comments(repo, pr)):
            body = comment.get("body") or ""
            if comment_author(comment) and body.startswith(marker):
                receipt = json.loads(body[len(marker) :])
                break
        if (
            not valid_human_acceptance(receipt, issue, head, pr=pr)[0]
            or authenticated_gate(pr, commit=head, issue=issue) is None
        ):
            raise FlowError("missing exact-head owner acceptance")
    latest = github_gate_data(endpoint)
    if (
        latest["head"]["sha"] != head
        or latest["base"]["ref"] != "main"
        or latest["base"].get("sha") != pull["base"].get("sha")
    ):
        raise FlowError("head or base changed during validation")


def confirm_acceptance_head(repo: str, pr: int, expected: str) -> None:
    latest = gh_json("pr", "view", str(pr), "--repo", repo, "--json", "headRefOid,state")
    if latest["state"] != "OPEN" or latest["headRefOid"] != expected:
        raise FlowError(f"PR #{pr} changed during acceptance. Review the current head before retrying.")


def accept_feature(root: Path, pr: int, data: dict[str, Any], tracking: int, repo: str, apply: bool) -> list[str]:
    graph = plan_by_tracking(root, tracking)
    if graph is None:
        raise FlowError(f"#{tracking} is not the main tracking issue of a published plan")
    evidence = recorded_acceptance(root, tracking, data["headRefOid"], pr=pr)
    if evidence is None:
        raise FlowError(
            f"no recorded human-accepted result for feature #{tracking}. Run /acceptance-result-recorder first."
        )
    for number in leaf_numbers(graph):
        check_assessments(number, data["headRefOid"], repo=repo)
    log = [f"evidence: {evidence.relative_to(root).as_posix()}", f"leaf evidence: {len(leaf_numbers(graph))} leaves"]
    if not apply:
        return [*log, f"planned: add `{MERGE_LABEL}` label to feature PR #{pr}"]
    confirm_acceptance_head(repo, pr, data["headRefOid"])
    gh_add = [GH, "pr", "edit", str(pr), "--repo", repo, "--add-label", MERGE_LABEL]
    subprocess.run(gh_add, check=True, capture_output=True)  # noqa: S603
    return [*log, f"applied: `{MERGE_LABEL}` label. The merge workflow merges the feature after CI."]


def accept(root: Path, pr: int, apply: bool) -> list[str]:
    owner, project, repo = project_config(root)
    data = gh_json("pr", "view", str(pr), "--repo", repo, "--json", "number,headRefName,headRefOid,isDraft,state")
    match = re.match(r"^[a-z]+/(\d+)-", data["headRefName"])
    if not match or data["state"] != "OPEN":
        raise FlowError(f"PR #{pr} is not an open ELIMS leaf pull request")
    if data["headRefName"].startswith(f"{INTEGRATION_PREFIX}/"):
        return accept_feature(root, pr, data, int(match.group(1)), repo, apply)
    issue = int(match.group(1))
    url = gh_json("issue", "view", str(issue), "--repo", repo, "--json", "url")["url"]
    evidence = recorded_acceptance(root, issue, data["headRefOid"], pr=pr)
    if evidence is None:
        raise FlowError(f"no recorded human-accepted result for #{issue}. Run /acceptance-result-recorder first.")
    check_assessments(issue, data["headRefOid"], repo=repo)
    command = [
        sys.executable,
        str(SKILLS / "08-human-acceptance-orchestrator" / "scripts" / "github_acceptance.py"),
        "--repo",
        repo,
        "--pr",
        str(pr),
        "--project-owner",
        owner,
        "--project",
        str(project),
        "--issue-url",
        url,
        "--candidate-commit",
        data["headRefOid"],
        "--human-outcome",
        "human-accepted",
        "--transition",
        "ready-to-merge",
    ]
    log = [f"evidence: {evidence.relative_to(root).as_posix()}"]
    if not apply:
        return [*log, "planned: move to Ready to merge", f"planned: add `{MERGE_LABEL}` label to PR #{pr}"]
    confirm_acceptance_head(repo, pr, data["headRefOid"])
    result = subprocess.run([*command, "--apply"], capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise FlowError(result.stderr.strip() or result.stdout.strip())
    confirm_acceptance_head(repo, pr, data["headRefOid"])
    gh_add = [GH, "pr", "edit", str(pr), "--repo", repo, "--add-label", MERGE_LABEL]
    subprocess.run(gh_add, check=True, capture_output=True)  # noqa: S603
    return [*log, "applied: Ready to merge", f"applied: `{MERGE_LABEL}` label. The merge workflow merges after CI."]


# --------------------------------------------------------------------------- accept limitations


def git(root: Path, *args: str, stdin: str | None = None, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=root,
        env=env,
        input=stdin.encode() if stdin is not None else None,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise FlowError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout.decode(errors="replace").strip()


def accept_limitations(
    root: Path, issue: int, *, by: str, reason: str, date: str, expect: str, apply: bool, gate_pr: int | None = None
) -> list[str]:
    """Show the limitations of the saved Chapter 6 evidence of a leaf, or record that a human accepts them."""
    # Imported here: the config workflow checks out this file without them.
    import assess_verification
    import learn
    from review_anchor import anchored_tree_id

    leaf = resolve_leaf(root, issue)
    if leaf["state"] != "OPEN":
        raise FlowError(f"#{issue} is not open")
    heads = git(root, "ls-remote", "--heads", "origin")
    branches = re.findall(rf"\trefs/heads/([a-z]+/{issue}-[a-z0-9-]+)$", heads, re.MULTILINE)
    if len(branches) != 1:
        raise FlowError(f"#{issue} needs exactly one leaf branch on the remote, found {len(branches)}")
    branch = branches[0]
    git(root, "fetch", "--quiet", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    tip = git(root, "rev-parse", f"refs/remotes/origin/{branch}")
    base_ref = "origin/" + str(leaf.get("integration_branch") or "main")
    paths = git(root, "diff", "--name-only", "--no-renames", "-z", f"{base_ref}...{tip}", "--").split("\0")
    if learn.observation_path(issue) in paths:
        paths = learn.candidate_paths(root, paths, [issue], git(root, "merge-base", base_ref, tip), tip)
    leaf["workflow_profile"], leaf["change_factors"] = effective_policy(
        leaf["workflow_profile"], leaf["change_factors"], paths
    )
    directory = "docs/product/traceability"
    try:
        receipt = json.loads(git(root, "show", f"{tip}:{directory}/ISSUE-{issue}-ch06.json"))
        git(root, "cat-file", "-e", f"{tip}:{directory}/ISSUE-{issue}-ch06-report.txt")
    except (FlowError, json.JSONDecodeError) as error:
        raise FlowError(f"#{issue} has no saved Chapter 6 evidence on {branch}") from error
    try:
        assessment = assess_verification.assess(
            receipt,
            expected_profile=leaf["workflow_profile"],
            expected_anchor=anchored_tree_id(root, tip, include_working_tree=False),
            expected_factors=leaf["change_factors"] or None,
        )
    except (assess_verification.VerificationReceiptError, AttributeError) as error:
        raise FlowError(f"#{issue}: the Chapter 6 receipt is invalid: {error}") from error
    if assessment.action == "block":
        raise FlowError(f"#{issue}: only limitations can be accepted: {'; '.join(assessment.blockers)}")
    if assessment.action == "pass":
        raise FlowError(f"#{issue} has no limitation to accept")

    evidence = receipt["evidence"]
    digest = receipt_digest(receipt)
    log = [f"branch: {branch} at {tip[:12]}", "limitations:"]
    for item in assessment.escalations:
        name = item.partition(":")[0]
        detail = f" ({evidence[name]['reason']})" if name in evidence else ""
        log.append(f"- {item}{detail}")
    log.append(f"receipt: {digest}")
    if not apply:
        return [*log, f"planned: record your decision on {branch}"]
    if not by.strip():
        raise FlowError("pass --by <human name>")
    if not reason.strip():
        raise FlowError("pass --reason with the human's reason for accepting the limitations")
    if not expect.strip():
        raise FlowError("pass --expect <receipt> from the plan, so that the decision covers what the human read")
    if expect.strip() != digest:
        raise FlowError("the evidence changed since the plan; show the limitations again")

    if automation_identity(by):
        raise FlowError("automation cannot accept limitations")
    if strict_gates() and gate_pr is None:
        raise FlowError("pass --gate-pr with the PR that will carry the decision for owner review")
    if gate_pr is not None and (type(gate_pr) is not int or not 1 <= gate_pr < 10**10):
        raise FlowError("invalid limitation gate PR")
    decision = limitation_decision(issue, receipt, assessment.escalations, by, reason, date)
    if gate_pr is not None:
        decision["gate_pr"] = gate_pr
    content = json.dumps(decision, indent=2, sort_keys=True) + "\n"
    blob = git(root, "hash-object", "-w", "--stdin", stdin=content)
    path = f"{directory}/ISSUE-{issue}-limitations.json"
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(folder) / "index")}
        git(root, "read-tree", tip, env=env)
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env)
    message = f"chore(repository): accept the Chapter 6 limitations of #{issue}"
    commit = git(root, "commit-tree", tree, "-p", tip, "-m", message)
    # Not forced: the push fails when the branch moved after the fetch.
    git(root, "push", "--quiet", "origin", f"{commit}:refs/heads/{branch}")
    return [
        *log,
        f"applied: {path} on {branch} ({commit[:12]})",
        (
            f"next: publish the exact decision on PR #{gate_pr} and obtain owner approval before resuming"
            if gate_pr
            else f"next: gh workflow run elims-delivery.yml -f issue={issue}"
        ),
    ]


# --------------------------------------------------------------------------- cli


def git_user(root: Path) -> str:
    result = subprocess.run(
        ["git", "config", "user.name"],  # noqa: S607
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip()


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.allow_abbrev = False
    parser.add_argument("--root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    gate_p = sub.add_parser("gate-record", help="show verified approval evidence as JSON")
    gate_p.add_argument("path", type=Path)
    approve_p = sub.add_parser("approve")
    approve_p.add_argument("paths", nargs="+", type=Path)
    approve_p.add_argument("--by")
    approve_p.add_argument("--gate-pr", type=int, help="PR that will carry the final document bytes")
    approve_p.add_argument("--date", default=dt.date.today().isoformat())
    approve_p.add_argument("--no-move", action="store_true")
    approve_p.add_argument("--apply", action="store_true")
    next_p = sub.add_parser("next")
    next_p.add_argument("target", nargs="?")
    leaf_p = sub.add_parser("leaf")
    leaf_p.add_argument("issue", type=int)
    approve_plan_p = sub.add_parser("approve-plan")
    approve_plan_p.add_argument("path", type=Path)
    approve_plan_p.add_argument("--date", default=dt.date.today().isoformat())
    approve_plan_p.add_argument("--apply", action="store_true")
    waves_p = sub.add_parser("waves")
    waves_p.add_argument("--apply", action="store_true")
    waves_p.add_argument("--limit", type=int, help="leaves in delivery at the same time (ELIMS_MAX_PARALLEL)")
    final = sub.add_parser("merge-check")
    final.add_argument("--issue", type=int, required=True)
    final.add_argument("--pr", type=int, required=True)
    final.add_argument("--head", required=True)
    merge_p = sub.add_parser("integration-merge")
    for option in ("issue", "pr"):
        merge_p.add_argument("--" + option, type=int, required=True)
    for option in ("head", "base", "base-sha"):
        merge_p.add_argument("--" + option, required=True)
    merge_p.add_argument("--apply", action="store_true")
    retry_p = sub.add_parser("retry")
    retry_p.add_argument("--apply", action="store_true")
    retry_p.add_argument("--wait-minutes", type=int, default=int(os.environ.get("ELIMS_RETRY_AFTER_MINUTES", "60")))
    retry_p.add_argument("--budget", type=int, default=DEFAULT_TRANSIENT_RETRIES)
    feature_p = sub.add_parser("feature-check")
    feature_p.add_argument("--tracking", type=int, required=True)
    config_p = sub.add_parser("config")
    config_p.add_argument("--github-output", action="store_true", help="also write key=value lines to $GITHUB_OUTPUT")
    accept_p = sub.add_parser("accept")
    accept_p.add_argument("--pr", type=int, required=True)
    accept_p.add_argument("--apply", action="store_true")
    limits_p = sub.add_parser("accept-limitations")
    limits_p.add_argument("--issue", type=int, required=True)
    limits_p.add_argument("--reason", default="", help="why the human accepts the limitations")
    limits_p.add_argument("--expect", default="", help="receipt digest that the plan printed")
    limits_p.add_argument("--by")
    limits_p.add_argument("--gate-pr", type=int, help="PR carrying the decision for owner approval")
    limits_p.add_argument("--date", default=dt.date.today().isoformat())
    limits_p.add_argument("--apply", action="store_true")
    # Subparsers do not inherit allow_abbrev.
    for child in sub.choices.values():
        child.allow_abbrev = False
    args = parser.parse_args(argv)
    root = args.root.resolve()

    try:
        if args.command == "gate-record":
            path = root / args.path
            if not path.resolve().is_relative_to(root):
                raise FlowError("artifact is outside the repository")
            artifact = load(path)
            record = artifact.gate_record()
            if not record or artifact.status not in {"approved", "accepted", "frozen"}:
                raise FlowError("no authenticated approval for this revision")
            print(json.dumps(redact.data(asdict(record)), sort_keys=True))
            return 0
        if args.command == "approve":
            by = args.by or git_user(root)
            if not by or (strict_gates() and automation_identity(by)):
                raise FlowError("pass --by <human name>")
            changes = plan_approval(args.paths, root, by, args.date, move=not args.no_move, gate_pr=args.gate_pr)
            for change in changes:
                moved = change.destination != change.artifact.path
                target = f" -> {change.destination.relative_to(root).as_posix()}" if moved else ""
                print(redact.text(f"{'approve' if args.apply else 'planned'} {rel(root, change.artifact)}{target}"))
            if not args.apply:
                return 2
            for line in apply_approval(changes, root):
                print(redact.text(line))
            if strict_gates() or args.gate_pr:
                print("next: commit the final files on the approval PR and obtain an owner review of its exact head")
                return 0
            step = next_step(root)
            print(redact.text(f"next: {step.command}"))
        elif args.command == "next":
            step = next_step(root, args.target)
            print(json.dumps(redact.data({"gate": step.gate, "command": step.command})))
        elif args.command == "leaf":
            print(json.dumps(redact.data(resolve_leaf(root, args.issue)), indent=2))
        elif args.command == "approve-plan":
            change = plan_policy_approval(args.path, root, args.date)
            target = change.destination.relative_to(root).as_posix()
            print(redact.text(f"{'approve' if args.apply else 'planned'} {rel(root, change.artifact)} -> {target}"))
            print(redact.text(f"basis: {change.fields['approval_basis']}"))
            if not args.apply:
                return 2
            for line in apply_approval([change], root):
                print(redact.text(line))
        elif args.command == "merge-check":
            merge_check(root, args.pr, args.issue, args.head)
        elif args.command == "integration-merge":
            integration_merge(root, args)
        elif args.command == "retry":
            _, _, repo = project_config(root)
            now = dt.datetime.now(dt.UTC)
            started = 0
            failed = False
            for graph in published_plans(root):
                states = issue_states(leaf_numbers(graph))
                for number in leaf_numbers(graph):
                    state = states[number]
                    if state["state"] != "OPEN" or READY_LABEL not in state["labels"]:
                        continue
                    notes = delivery_notes(issue_comments(repo, number))
                    decision = retry_decision(notes, now, args.wait_minutes, args.budget)
                    print(redact.text(f"#{number}: {decision}"))
                    if decision == "retry" and args.apply:
                        retry_id = uuid.uuid4().hex
                        marker = {"class": "retrying", "retry_id": retry_id, "at": now.isoformat(timespec="seconds")}
                        text = "Restarting the delivery after a transient stop.\n\n"
                        text += f"<!-- elims-delivery: {json.dumps(marker)} -->"
                        comment = [GH, "issue", "comment", str(number), "--repo", repo, "--body", text]
                        dispatch = [GH, "workflow", "run", "elims-delivery.yml", "--repo", repo]
                        dispatch += ["-f", f"issue={number}", "-f", f"retry_id={retry_id}"]
                        stage = "comment"
                        try:
                            subprocess.run(comment, check=True, capture_output=True)  # noqa: S603
                            stage = "dispatch"
                            subprocess.run(dispatch, check=True, capture_output=True)  # noqa: S603
                        except (OSError, subprocess.SubprocessError):
                            # A lost response may hide a queued run. Preserve its retry marker.
                            failed = True
                            print(redact.text(f"#{number}: retry {stage} failed"), file=sys.stderr)
                            continue
                        started += 1
            print(redact.text(f"started {started} delivery run(s)"))
            return int(failed)
        elif args.command == "waves":
            graphs = published_plans(root)
            states = issue_states(sorted({n for graph in graphs for n in graph.numbers.values()}))
            for graph in graphs:
                if publication_path(graph.plan.path).is_file():
                    for local_id, number in graph.numbers.items():
                        verify_issue_marker(local_id, states[number]["body"])
            mark_merge_blocks(root, states)
            planned = plan_waves(graphs, states, max_parallel(args.limit))
            for plan_id, number in planned:
                print(redact.text(f"{'label' if args.apply else 'planned'} #{number} ({plan_id}) with {READY_LABEL}"))
                if args.apply:
                    edit = [GH, "issue", "edit", str(number), "--add-label", READY_LABEL]
                    subprocess.run(edit, check=True, capture_output=True)  # noqa: S603
            if not planned:
                print("no leaf is eligible")
            return 0 if args.apply or not planned else 2
        elif args.command == "feature-check":
            feature_graph = plan_by_tracking(root, args.tracking)
            if feature_graph is None or plan_mode(feature_graph.plan) != FEATURE_MODE:
                raise FlowError(f"#{args.tracking} is not the main tracking issue of a feature-mode plan")
            states = issue_states(leaf_numbers(feature_graph))
            waiting = sorted(n for n, state in states.items() if not state.get("done"))
            if waiting:
                raise FlowError("leaves not completed: " + ", ".join(f"#{n}" for n in waiting))
            print(redact.text(f"{feature_graph.plan.ident}: every leaf of #{args.tracking} is completed"))
        elif args.command == "config":
            config = read_project_config(root)
            data = {
                "repository": config.repository,
                "owner": config.owner,
                "project": config.number,
                "enabled": config.enabled_for(os.environ.get("GITHUB_REPOSITORY")),
            }
            if redact.data(data) != data:
                raise FlowError("refusing to export credentials in project configuration")
            print(json.dumps(data))
            output = os.environ.get("GITHUB_OUTPUT")
            if args.github_output and output:
                with Path(output).open("a", encoding="utf-8") as handle:
                    for key, value in data.items():
                        handle.write(f"{key}={str(value).lower() if isinstance(value, bool) else value}\n")
        elif args.command == "accept":
            for line in accept(root, args.pr, args.apply):
                print(redact.text(line))
            return 0 if args.apply else 2
        elif args.command == "accept-limitations":
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")  # agents write the limitations in any characters
            for line in accept_limitations(
                root,
                args.issue,
                by=args.by or git_user(root),
                reason=args.reason,
                date=args.date,
                expect=args.expect,
                gate_pr=args.gate_pr,
                apply=args.apply,
            ):
                print(redact.text(line))
            return 0 if args.apply else 2
    except FlowError as error:
        print(redact.text(f"blocked: {error}"), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
