"""Run one labelled ELIMS leaf from Chapter 5 to the human gate without stopping.

The runner starts each chapter orchestrator in its own headless Claude Code
session (a fresh context), checks its verdict, and continues only on success:

    Ch.05 implementation -> Ch.06 verification and validation
    -> Ch.07 technical documentation
    -> policy-approved waiver: ready to merge (the merge workflow merges after CI)
    -> acceptance required: Ch.08 preparation, stop at ready-for-human-acceptance

Agents never push, open or mark pull requests, or change Project status. With
``--publish``, the runner does those steps itself between chapters. The human
authorizes them upfront: the ``rdy-to-implement`` label is the implementation
gate, and ``--publish`` is an explicit choice when the runner starts. Without
``--publish``, the runner keeps all work local and prints the planned GitHub
operations.

The runner stops at the first blocked or failed chapter and moves the issue to
``Blocked`` (with ``--publish``).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import assess_documentation as documentation_assessment  # noqa: E402
import assess_verification as verification_assessment  # noqa: E402
from review_anchor import anchored_tree_id  # noqa: E402
from run_manifest import RunManifest, artifact_hashes  # noqa: E402
from workflow_policy import (  # noqa: E402
    CONVENTIONAL_TYPE,
    MERGE_LABEL,
    POLICY_VERSION,
    delivery_chapters,
    human_acceptance_required,
    risk_policy,
)

SKILLS = SCRIPTS.parents[1]
GITHUB_PR = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_pr.py"
GITHUB_PROJECT = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"


@dataclass(frozen=True)
class ChapterRun:
    key: str
    command: str
    success: str
    verdicts: tuple[str, ...]


CHAPTERS = {
    "ch05": ChapterRun(
        "ch05",
        "/implementation-orchestrator",
        "implementation-complete",
        ("implementation-complete", "implementation-blocked"),
    ),
    "ch06": ChapterRun(
        "ch06",
        "/verification-and-validation-orchestrator",
        "verified-and-agent-validated",
        ("verified-and-agent-validated", "verification-and-validation-blocked"),
    ),
    "ch07": ChapterRun(
        "ch07",
        "/technical-documentation-orchestrator",
        "documentation-complete",
        ("documentation-complete", "documentation-blocked"),
    ),
    "ch08": ChapterRun(
        "ch08",
        "/human-acceptance-orchestrator",
        "ready-for-human-acceptance",
        ("ready-for-human-acceptance", "human-acceptance-blocked", "human-accepted", "human-rejected"),
    ),
}

AUTONOMY = """
Run this chapter autonomously. No human is present, and permission prompts are refused.

The AFK delivery runner owns every Git remote and GitHub operation of this chapter: commits, pushes,
draft pull requests, the pull-request ready state, and Project status transitions. Do not run them
and do not ask for authorization for them. Plan them without --apply where the chapter requires a
plan, and record the plan in your report. The runner applies them after your verdict.

Do not merge, deploy, publish, close issues, change secrets, access production, or bypass a failed or
blocked gate. Do not switch branches or edit files outside this checkout. Preserve unrelated work.

End your final response with exactly one line: VERDICT: <verdict>
""".strip()


def load_flow() -> ModuleType:
    spec = importlib.util.spec_from_file_location("elims_flow", SCRIPTS / "flow.py")
    if spec is None or spec.loader is None:
        raise ImportError("flow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def parse_verdict(text: str, chapter: ChapterRun) -> str | None:
    lines: list[str] = re.findall(r"^\s*VERDICT:\s*`?([a-z-]+)`?\s*$", text, re.MULTILINE)
    if lines:
        return lines[-1]
    found = [verdict for verdict in chapter.verdicts if re.search(rf"`?{re.escape(verdict)}`?", text)]
    return found[0] if len(found) == 1 else None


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


def pr_title(leaf: dict[str, Any]) -> str:
    description = re.sub(r"^\[[^\]]*\]\s*", "", leaf["title"]).strip()
    description = description[:1].lower() + description[1:]
    return f"{CONVENTIONAL_TYPE.get(leaf['type'], 'feat')}({leaf['scope']}): {description}"


def chapter_prompt(chapter: ChapterRun, leaf: dict[str, Any], reports: dict[str, Path], base: str) -> str:
    package = f'"{leaf["url"]}" "{leaf["prd"]}" "{leaf["specification"]}" "{leaf["architecture"]}"'
    matrix = f"docs/product/traceability/{leaf['local_id']}.md"
    extra = {
        "ch05": f"Use commit {base} as the review-anchor base and record it as base_commit in the matrix. "
        "Before any phase, confirm through a read-only query that the issue still has rdy-to-implement.",
        "ch06": f'Chapter 5 report: "{reports.get("ch05", "")}". Traceability matrix: "{matrix}".',
        "ch07": f'Chapter 6 report: "{reports.get("ch06", "")}". Traceability matrix: "{matrix}". '
        "The runner opened or will open the draft pull request for this branch.",
        "ch08": f'Chapter 7 report: "{reports.get("ch07", "")}". Traceability matrix: "{matrix}". '
        "Prepare the human E2E plan and stop at ready-for-human-acceptance. Never simulate the human.",
    }[chapter.key]
    if chapter.key == "ch06":
        extra += (
            f' Write the machine-readable evidence receipt to "{leaf["verification_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, and the exact review-anchor tree."
        )
    elif chapter.key == "ch07":
        extra += (
            f' Write the documentation receipt to "{leaf["documentation_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, implementation anchor "
            f"{leaf['implementation_anchor']}, and implementation files {leaf['implementation_files']}."
        )
    previous = {"ch06": "ch05", "ch07": "ch06", "ch08": "ch07"}.get(chapter.key)
    args = package if previous is None else f'{package} "{reports.get(previous, "")}" "{matrix}"'
    return f"{chapter.command} {args}\n\nBranch: {leaf['branch']}. {extra}\n\n{AUTONOMY}"


@dataclass
class Runner:
    root: Path
    publish: bool
    dry_run: bool
    log_dir: Path
    log: list[str] = field(default_factory=list)
    execute: Callable[[list[str], Path], subprocess.CompletedProcess[str]] | None = None
    manifest: RunManifest | None = None

    def run(
        self,
        command: list[str],
        *,
        mutation: bool = False,
        mutation_key: str | None = None,
        check: bool = True,
    ) -> str:
        shown = " ".join(command)
        if mutation_key and self.manifest and self.manifest.operation_completed(mutation_key):
            self.log.append(f"resumed: {mutation_key} already completed")
            return ""
        if self.dry_run or (mutation and not self.publish):
            self.log.append(f"planned: {shown}")
            return ""
        execute = self.execute or (
            lambda cmd, cwd: subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603
        )
        result = execute(command, self.root)
        self.log.append(f"ran: {shown} -> {result.returncode}")
        if check and result.returncode != 0:
            raise RuntimeError(f"{shown} failed: {result.stderr.strip() or result.stdout.strip()}")
        if result.returncode == 0 and mutation_key and self.manifest:
            self.manifest.complete_operation(mutation_key)
        return result.stdout

    def status(self, leaf: dict[str, Any], owner: str, project: int, from_status: str, to: str) -> None:
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        command += ["--url", leaf["url"], "--to", to, "--from-status", from_status, "--apply"]
        self.run(command, mutation=True, mutation_key=f"status:{from_status}->{to}")

    def commit(self, message: str) -> None:
        if self.dry_run:
            self.log.append(f"planned: commit '{message}'")
            return
        if not self.publish:
            return
        if self.run(["git", "status", "--porcelain"]).strip():
            self.run(["git", "add", "-A"])
            self.run(["git", "commit", "-m", message])

    def claude(self, chapter: ChapterRun, prompt: str, args: argparse.Namespace) -> str:
        if self.dry_run:
            self.log.append(f"planned: claude -p '{prompt.splitlines()[0]} ...'")
            return chapter.success
        binary = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
        command = [binary, "-p", "--permission-mode", args.permission_mode, "--max-turns", str(args.max_turns)]
        command += ["--output-format", "stream-json", "--verbose", prompt]
        self.log_dir.mkdir(parents=True, exist_ok=True)
        stream = self.run(command, check=False)
        (self.log_dir / f"{chapter.key}.jsonl").write_text(stream, encoding="utf-8")
        text = result_text(stream)
        (self.log_dir / f"{chapter.key}-report.md").write_text(text, encoding="utf-8")
        return parse_verdict(text, chapter) or "unknown"


def deliver(args: argparse.Namespace, runner: Runner, leaf: dict[str, Any], config: tuple[str, int, str]) -> str:
    owner, project, repo = config
    if leaf["state"] != "OPEN" or not leaf["ready"]:
        raise RuntimeError(f"#{leaf['issue']} must be open and carry rdy-to-implement")
    title = pr_title(leaf)
    base = runner.run(["git", "merge-base", "HEAD", args.base]).strip() or args.base
    head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
    identity = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "base": base,
        "policy_version": leaf["policy_version"],
        "workflow_profile": leaf["workflow_profile"],
        "risk": leaf["risk"],
        "artifacts": artifact_hashes(
            runner.root,
            [leaf["plan"], leaf["prd"], leaf["specification"], leaf["architecture"]],
        ),
    }
    runner.manifest = RunManifest.open(runner.log_dir, identity)
    evidence_directory = runner.root / "docs" / "product" / "traceability"
    evidence_stem = f"ISSUE-{leaf['issue']}"
    leaf["verification_receipt"] = str(evidence_directory / f"{evidence_stem}-ch06.json")
    leaf["documentation_receipt"] = str(evidence_directory / f"{evidence_stem}-ch07.json")
    runner.manifest.assert_resumable(head)
    state = runner.manifest.snapshot()
    if state["outcome"]:
        runner.log.append(f"resumed terminal outcome: {state['outcome']}")
        return str(state["outcome"])
    completed = set(state["completed_chapters"])
    reports = {key: Path(path) for key, path in state["evidence"].items()}
    current = {
        "ch07": "Human acceptance",
        "ch06": "Technical documentation",
        "ch05": "Technical verification",
    }.get(next((key for key in ("ch07", "ch06", "ch05") if key in completed), ""), "Ready to implement")

    def move(to: str) -> None:
        nonlocal current
        runner.status(leaf, owner, project, current, to)
        current = to

    if not completed:
        move("Implementation")
    policy = risk_policy({f"risk:{leaf['risk']}"})
    labels = {f"risk:{leaf['risk']}"}
    factors = leaf.get("change_factors", [])
    plan = delivery_chapters(labels, leaf["workflow_profile"], factors)
    for key in plan:
        if key in completed:
            runner.log.append(f"resumed: {key} already completed")
            continue
        chapter = CHAPTERS[key]
        runner.manifest.start_chapter(key, int(leaf.get("retry_budget", 3)))
        phase_start_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
        if key == "ch07" and not runner.dry_run:
            leaf["implementation_anchor"] = anchored_tree_id(runner.root, phase_start_head, include_working_tree=False)
            changed = runner.run(["git", "diff", "--name-only", base, phase_start_head])
            leaf["implementation_files"] = sorted(filter(None, changed.splitlines()))
        elif key == "ch07":
            leaf["implementation_anchor"] = "dry-run"
            leaf["implementation_files"] = []
        verdict = runner.claude(chapter, chapter_prompt(chapter, leaf, reports, base), args)
        reports[key] = runner.log_dir / f"{key}-report.md"
        if key == "ch06" and verdict == chapter.success and not runner.dry_run:
            candidate_tree = anchored_tree_id(runner.root, "HEAD", include_working_tree=True)
            try:
                assessment = verification_assessment.load_and_assess(
                    Path(leaf["verification_receipt"]),
                    expected_profile=leaf["workflow_profile"],
                    expected_anchor=candidate_tree,
                    expected_factors=leaf.get("change_factors") or None,
                )
            except verification_assessment.VerificationReceiptError as error:
                verdict = f"verification-evidence-invalid: {error}"
            else:
                (evidence_directory / f"{evidence_stem}-ch06-assessment.json").write_text(
                    json.dumps(assessment.__dict__, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                if assessment.action != "pass":
                    verdict = f"verification-confidence-{assessment.action}"
        elif key == "ch07" and verdict == chapter.success and not runner.dry_run:
            tracked = runner.run(["git", "diff", "--name-only", phase_start_head])
            untracked = runner.run(["git", "ls-files", "--others", "--exclude-standard"])
            documentation_files = sorted(set(filter(None, (*tracked.splitlines(), *untracked.splitlines()))))
            documentation_anchor = anchored_tree_id(runner.root, "HEAD", include_working_tree=True)
            try:
                assessment = documentation_assessment.load_and_assess(
                    Path(leaf["documentation_receipt"]),
                    expected_profile=leaf["workflow_profile"],
                    expected_factors=leaf.get("change_factors") or None,
                    expected_implementation_anchor=leaf["implementation_anchor"],
                    expected_documentation_anchor=documentation_anchor,
                    expected_documentation_files=documentation_files,
                )
            except documentation_assessment.DocumentationReceiptError as error:
                verdict = f"documentation-evidence-invalid: {error}"
            else:
                (evidence_directory / f"{evidence_stem}-ch07-assessment.json").write_text(
                    json.dumps(assessment.__dict__, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                if assessment.action != "pass":
                    verdict = "documentation-drift-blocked"
        if verdict != chapter.success:
            runner.manifest.block_chapter(key, verdict)
            runner.status(leaf, owner, project, current, "Blocked")
            return f"{key}: {verdict}"
        runner.commit(f"{title} ({key} evidence, #{leaf['issue']})")
        if key == "ch05":
            move("Technical verification")
        elif key == "ch06":
            runner.run(
                ["git", "push", "-u", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch06",
            )
            body = runner.log_dir / "pr-body.md"
            if not runner.dry_run:
                body.parent.mkdir(parents=True, exist_ok=True)
                body.write_text(
                    f"Closes #{leaf['issue']}\n\nDelivered by the ELIMS AFK delivery runner.\n\n"
                    f"- Plan: `{leaf['plan']}`\n- Risk: `risk:{leaf['risk']}`\n"
                    f"- Workflow profile: `{leaf['workflow_profile']}`\n- Policy: `{leaf['policy_version']}`\n",
                    encoding="utf-8",
                )
            pr = [sys.executable, str(GITHUB_PR), "--repo", repo, "--branch", leaf["branch"], "--open-draft"]
            pr += ["--title", title, "--body-file", str(body), "--base", args.base.removeprefix("origin/"), "--apply"]
            runner.run(pr, mutation=True, mutation_key="pull-request:open-draft")
            move("Agent system validation")
            move("Technical documentation")
        elif key == "ch07":
            runner.run(
                ["git", "push", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch07",
            )
            ready = [sys.executable, str(GITHUB_PR), "--repo", repo, "--branch", leaf["branch"], "--ready", "--apply"]
            runner.run(ready, mutation=True, mutation_key="pull-request:ready")
            move("Human acceptance")
            acceptance_required = human_acceptance_required(labels, leaf["workflow_profile"], factors)
            if not acceptance_required and policy.automatic_merge:
                move("Ready to merge")
                label = ["gh", "pr", "edit", leaf["branch"], "--repo", repo, "--add-label", MERGE_LABEL]
                runner.run(label, mutation=True, mutation_key="pull-request:auto-merge-label")
                outcome = "ready-to-merge (policy permits human-acceptance waiver)"
                final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
                runner.manifest.complete_chapter(key, final_head, str(reports[key]))
                runner.manifest.finish(outcome)
                return outcome
        elif key == "ch08":
            runner.run(
                ["git", "push", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch08",
            )
            outcome = "ready-for-human-acceptance"
            final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
            runner.manifest.complete_chapter(key, final_head, str(reports[key]))
            runner.manifest.finish(outcome)
            return outcome
        final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
        runner.manifest.complete_chapter(key, final_head, str(reports[key]))
    return "unknown"


def prepare_checkout(args: argparse.Namespace, runner: Runner, leaf: dict[str, Any]) -> Path:
    branch = leaf["branch"]
    heads = runner.run(["git", "ls-remote", "--heads", "origin"]).split()
    pattern = re.compile(rf"^refs/heads/([a-z]+/{leaf['issue']}-[a-z0-9-]+)$")
    existing = next((m.group(1) for ref in heads if (m := pattern.match(ref))), None)
    if existing:
        branch = leaf["branch"] = existing
        runner.run(["git", "fetch", "origin", branch])
    if args.in_place:
        exists = runner.run(["git", "rev-parse", "--verify", "--quiet", branch], check=False).strip()
        source = branch if exists else (f"origin/{branch}" if existing else args.base)
        runner.run(["git", "checkout", "-B", branch, source])
        return runner.root
    worktree_root = Path(args.worktree_root or runner.root.parent / f"{runner.root.name}-worktrees")
    path: Path = worktree_root / branch.replace("/", "-")
    if not path.exists():
        source = f"origin/{branch}" if existing else args.base
        runner.run(["git", "worktree", "add", "-B", branch, str(path), source])
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--publish", action="store_true", help="push, open the draft PR, and move Project status")
    parser.add_argument("--in-place", action="store_true", help="use this checkout (CI) instead of a worktree")
    parser.add_argument("--worktree-root", type=Path)
    parser.add_argument("--max-turns", type=int, default=200)
    parser.add_argument("--permission-mode", default=os.environ.get("ELIMS_AFK_PERMISSION_MODE", "auto"))
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/afk-delivery"))
    parser.add_argument("--skip-sync", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print every step without running Claude or git")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    flow = load_flow()
    leaf = flow.resolve_leaf(root, args.issue)
    config = flow.project_config(root)
    log_dir = (root / args.log_dir / str(args.issue)).resolve()
    runner = Runner(root=root, publish=args.publish, dry_run=args.dry_run, log_dir=log_dir)
    if not args.dry_run:
        runner.run(["git", "fetch", "--quiet", "origin", args.base.removeprefix("origin/")])
    runner.root = prepare_checkout(args, runner, leaf)
    if not (args.skip_sync or args.dry_run):
        sync = ["uv", "sync", "--locked", "--all-packages", "--all-extras", "--group", "dev", "--group", "quality"]
        runner.run(sync)

    try:
        outcome = deliver(args, runner, leaf, config)
    except RuntimeError as error:
        outcome = f"error: {error}"
    summary = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "risk": leaf["risk"],
        "workflow_profile": leaf["workflow_profile"],
        "policy_version": leaf.get("policy_version", POLICY_VERSION),
        "outcome": outcome,
    }
    summary["log"] = runner.log
    print(json.dumps(summary, indent=2))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write(f"### ELIMS delivery #{leaf['issue']}\n\n`{leaf['branch']}`: **{outcome}**\n")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"outcome={outcome}\nbranch={leaf['branch']}\nrisk={leaf['risk']}\n")
    success = outcome.startswith(("ready-to-merge", "ready-for-human-acceptance"))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
