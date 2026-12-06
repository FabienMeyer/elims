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
- ``waves [--apply]``: add ``rdy-to-implement`` to every open leaf of an
  approved, published plan whose dependencies are all closed as completed.
- ``config [--github-output]``: print the repository and Project from
  ``.github/elims-project.yml``, and whether the current workflow runs in that
  repository.
- ``accept --pr N [--apply]``: after a recorded ``human-accepted`` result, move
  the issue to ``Ready to merge`` and add the ``auto-merge`` label. The merge
  workflow merges after CI passes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
for import_root in (SCRIPTS, SHARED):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from merge_readiness import valid_human_acceptance  # noqa: E402
from workflow_policy import (  # noqa: E402
    MERGE_LABEL,
    POLICY_VERSION,
    READY_LABEL,
    TYPE_TO_BRANCH,
    profile_name,
    risk_label,
)

SKILLS = SCRIPTS.parents[1]
PROJECT_SCRIPT = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"
GH = shutil.which("gh") or "gh"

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
        return self.status in {"approved", "frozen", "accepted"}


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


def plan_approval(paths: list[Path], root: Path, by: str, today: str, move: bool = True) -> list[Change]:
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
        destination = approved_destination(artifact.path, artifact.kind) if move else artifact.path
        changes.append(Change(artifact, fields, destination))
    return changes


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

    package = f"{rel(root, prd)} {rel(root, spec)} {rel(root, architecture)}"
    plans = [a for a in artifacts if a.kind == "issue-plan" and str(a.meta.get("related_prd")) == prd.ident]
    plans = [p for p in plans if spec.ident in as_list(p.meta.get("related_specifications"))]
    if not plans:
        return Step(None, f"/product-reviewer {package}  then  /issue-shaper {package}")
    plan = max(plans, key=lambda a: (str(a.meta.get("updated") or ""), a.ident))
    if plan.meta.get("issue_review") != "pass":
        return Step(None, f"/issue-shaper {package}")
    if not plan.approved:
        return Step("issue-plan approval (covers every label wave)", f"/approve {rel(root, plan)}")
    if plan.meta.get("github_publication") != "published":
        review = next(iter(sorted(plan.path.parent.glob(f"{plan.ident}-*review*.md"))), None)
        repo = plan.meta.get("github_repository") or "<owner/repository>"
        review_path = review.relative_to(root).as_posix() if review else "<issue-review report>"
        return Step(None, f"/github-issue-publisher {rel(root, plan)} {review_path} {repo}")
    return Step(
        None,
        "Leaves run on their own: labelled leaves start the delivery workflow, and the label-wave "
        "workflow labels the next leaves when their dependencies close. Run one locally with /deliver <issue>.",
    )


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


def plan_graph(plan: Artifact) -> PlanGraph:
    body = plan.path.read_text(encoding="utf-8")
    numbers, tracking = {}, set()
    for row in table_rows(body, "GitHub publication"):
        found = re.match(r"#(\d+)", row[1]) if len(row) > 1 else None
        if found:
            numbers[row[0]] = int(found.group(1))
            if len(row) > 4 and "type:tracking" in row[4]:
                tracking.add(row[0])
    depends = {row[0]: expand_ids(row[1]) for row in table_rows(body, "Dependency order") if len(row) > 1}
    ownership = {
        row[0]: {item.strip().lower() for item in row[1].split(",") if item.strip()}
        for row in table_rows(body, "Parallel ownership")
        if len(row) > 1
    }
    return PlanGraph(plan, numbers, tracking, depends, ownership)


def published_plans(root: Path) -> list[PlanGraph]:
    return [
        plan_graph(a)
        for a in discover(root)
        if a.kind == "issue-plan" and a.approved and a.meta.get("github_publication") == "published"
    ]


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
    if retry_budget < 1:
        raise FlowError(f"#{number}: retry budget must be at least 1")
    scope_match = re.match(r"\[([a-z]+)\]", issue["title"])
    scope = scope_match.group(1) if scope_match else "repository"
    branch_type = TYPE_TO_BRANCH.get(type_label, "feat")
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
    }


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


def issue_states(numbers: list[int]) -> dict[int, dict[str, Any]]:
    states = {}
    for number in numbers:
        data = gh_json("issue", "view", str(number), "--json", "state,stateReason,labels")
        states[number] = {
            "state": data["state"],
            "done": data["state"] == "CLOSED" and data.get("stateReason") == "COMPLETED",
            "labels": [label["name"] for label in data["labels"]],
        }
    return states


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


def recorded_acceptance(root: Path, issue: int, commit: str) -> Path | None:
    directory = root / "docs" / "product" / "traceability"
    for path in sorted(directory.glob(f"ISSUE-{issue}-acceptance.json")):
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        valid, _ = valid_human_acceptance(receipt, issue, commit)
        if valid:
            return path
    return None


def accept(root: Path, pr: int, apply: bool) -> list[str]:
    owner, project, repo = project_config(root)
    data = gh_json("pr", "view", str(pr), "--repo", repo, "--json", "number,headRefName,headRefOid,isDraft,state")
    match = re.match(r"^[a-z]+/(\d+)-", data["headRefName"])
    if not match or data["state"] != "OPEN":
        raise FlowError(f"PR #{pr} is not an open ELIMS leaf pull request")
    issue = int(match.group(1))
    url = gh_json("issue", "view", str(issue), "--repo", repo, "--json", "url")["url"]
    evidence = recorded_acceptance(root, issue, data["headRefOid"])
    if evidence is None:
        raise FlowError(f"no recorded human-accepted result for #{issue}. Run /acceptance-result-recorder first.")
    evidence_directory = root / "docs" / "product" / "traceability"
    try:
        verification = json.loads((evidence_directory / f"ISSUE-{issue}-ch06-assessment.json").read_text())
        documentation = json.loads((evidence_directory / f"ISSUE-{issue}-ch07-assessment.json").read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise FlowError(f"missing or malformed merge-readiness evidence for #{issue}: {error}") from error
    if verification.get("confidence") != "high" or verification.get("action") != "pass":
        raise FlowError(f"#{issue}: Chapter 6 evidence is not high/pass")
    if documentation.get("action") != "pass":
        raise FlowError(f"#{issue}: Chapter 7 evidence is not pass")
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
    result = subprocess.run([*command, "--apply"], capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise FlowError(result.stderr.strip() or result.stdout.strip())
    gh_add = [GH, "pr", "edit", str(pr), "--repo", repo, "--add-label", MERGE_LABEL]
    subprocess.run(gh_add, check=True, capture_output=True)  # noqa: S603
    return [*log, "applied: Ready to merge", f"applied: `{MERGE_LABEL}` label. The merge workflow merges after CI."]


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    approve_p = sub.add_parser("approve")
    approve_p.add_argument("paths", nargs="+", type=Path)
    approve_p.add_argument("--by")
    approve_p.add_argument("--date", default=dt.date.today().isoformat())
    approve_p.add_argument("--no-move", action="store_true")
    approve_p.add_argument("--apply", action="store_true")
    next_p = sub.add_parser("next")
    next_p.add_argument("target", nargs="?")
    leaf_p = sub.add_parser("leaf")
    leaf_p.add_argument("issue", type=int)
    waves_p = sub.add_parser("waves")
    waves_p.add_argument("--apply", action="store_true")
    config_p = sub.add_parser("config")
    config_p.add_argument("--github-output", action="store_true", help="also write key=value lines to $GITHUB_OUTPUT")
    accept_p = sub.add_parser("accept")
    accept_p.add_argument("--pr", type=int, required=True)
    accept_p.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    try:
        if args.command == "approve":
            by = args.by or git_user(root)
            if not by:
                raise FlowError("pass --by <human name>")
            changes = plan_approval(args.paths, root, by, args.date, move=not args.no_move)
            for change in changes:
                moved = change.destination != change.artifact.path
                target = f" -> {change.destination.relative_to(root).as_posix()}" if moved else ""
                print(f"{'approve' if args.apply else 'planned'} {rel(root, change.artifact)}{target}")
            if not args.apply:
                return 2
            for line in apply_approval(changes, root):
                print(line)
            step = next_step(root)
            print(f"next: {step.command}")
        elif args.command == "next":
            step = next_step(root, args.target)
            print(json.dumps({"gate": step.gate, "command": step.command}))
        elif args.command == "leaf":
            print(json.dumps(resolve_leaf(root, args.issue), indent=2))
        elif args.command == "waves":
            planned = []
            for graph in published_plans(root):
                states = issue_states(sorted(graph.numbers.values()))
                planned += [(graph.plan.ident, n) for n in eligible_wave(graph, states)]
            for plan_id, number in planned:
                print(f"{'label' if args.apply else 'planned'} #{number} ({plan_id}) with {READY_LABEL}")
                if args.apply:
                    edit = [GH, "issue", "edit", str(number), "--add-label", READY_LABEL]
                    subprocess.run(edit, check=True, capture_output=True)  # noqa: S603
            if not planned:
                print("no leaf is eligible")
            return 0 if args.apply or not planned else 2
        elif args.command == "config":
            config = read_project_config(root)
            data = {
                "repository": config.repository,
                "owner": config.owner,
                "project": config.number,
                "enabled": config.enabled_for(os.environ.get("GITHUB_REPOSITORY")),
            }
            print(json.dumps(data))
            output = os.environ.get("GITHUB_OUTPUT")
            if args.github_output and output:
                with Path(output).open("a", encoding="utf-8") as handle:
                    for key, value in data.items():
                        handle.write(f"{key}={str(value).lower() if isinstance(value, bool) else value}\n")
        elif args.command == "accept":
            for line in accept(root, args.pr, args.apply):
                print(line)
            return 0 if args.apply else 2
    except FlowError as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
