"""Run ELIMS planning unattended: from an approved definition to published issues on main.

The human approves the PRD and then the definition (specification and ADR or
no-ADR assessment). When that package reaches ``main``, the ELIMS planning
workflow starts this runner. For each package whose plan is not published yet
(``flow.py planning_targets``) it runs these stages:

    shape    headless /delivery-planning-orchestrator in autopilot mode:
             product review, issue shaping, and independent issue review
    approve  the runner records the policy approval of the reviewed plan
             (``flow.py approve-plan``); the human definition approval is its basis
    publish  trusted issue reconciliation, native hierarchy and publication table

The runner commits each stage on ``chore/no-issue-plan-<prd>``, pushes it,
opens the pull request, waits for CI, and merges it. The plan on ``main`` then
starts the label-wave workflow, which labels the first leaf.

When a session needs a human decision, the runner opens or updates one issue
labelled ``elims-planning`` with the questions and stops. A maintainer answers
in a comment. The hourly label-wave run calls ``--dispatch-answered``, which
starts the planning workflow again for every planning issue whose last comment
is a gate owner's answer; the runner gives every answer to the next session.

Agents never approve, push, open pull requests, or merge. ``--publish`` is the
runner's authorization for those steps; without it every remote step is only
printed.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import redact  # noqa: E402
from afk_delivery import load_flow  # noqa: E402
from merge_readiness import comment_author, comment_pages  # noqa: E402
from runner_gates import ChapterRun  # noqa: E402
from runner_publication import SESSION_CONTROLS, PublicationRunner, inspect_chapter  # noqa: E402

PLANNING_LABEL = "elims-planning"
RUNNER_MARKER = "<!-- elims-planning-runner -->"
TARGET_MARKER = re.compile(r"<!-- elims-planning: (PRD-[\w-]+) -->")
GRANT_VARIABLE = "ELIMS_AUTOPILOT_GRANT"

SHAPE = ChapterRun(
    "plan-shape",
    "/issue-shaper",
    "issue-plan-reviewed",
    ("issue-plan-reviewed", "planning-needs-decision", "delivery-planning-blocked"),
)
PUBLISH = ChapterRun(
    "plan-publish",
    "/delivery-planning-orchestrator",
    "delivery-planning-complete",
    ("delivery-planning-complete", "planning-needs-decision", "delivery-planning-blocked"),
)

AUTONOMY = """
Run autonomously. No human is present, and permission prompts are refused.

The runner owns issue publication, commits, pushes, pull requests, merges, approvals, and labels.
Do not run them. Do not
run flow.py approve or approve-plan. Do not switch branches or edit files outside this checkout.

Take the recommended option yourself for every decision that is reversible and stays inside the approved
PRD, specification, and architecture result. Record each such decision, its options, and its reason in the
plan's "Agent decisions" section. Stop with `planning-needs-decision` only for a decision that changes
approved scope or behavior, accepts a new risk, needs a fact that is not in the repository, or would
lower a profile. Then list each question under a "## Questions" heading in your final response, with the
options, their consequences, and your recommendation.

Read .claude/learning/lessons.md and apply its lessons. A question that is risky under
.claude/skills/sw-factory/skills/shared/rules/autonomous-decisions.md is a `planning-needs-decision`
question; record every other decision as [AGENT-DECISION]. Review loops follow the five-round limit;
report follow-ups and observations in their blocks (review-convergence rule) and do not loop on them.

End your final response with exactly one line: VERDICT: <verdict>
""".strip()


@dataclasses.dataclass(frozen=True)
class IssueDraft:
    identifier: str
    title: str
    body: str
    parent: str | None
    labels: tuple[str, ...]


def publication_drafts(text: str, plan_id: str) -> list[IssueDraft]:
    """Read the approved issue plan template. Reject ambiguous records before any GitHub call."""

    def one(pattern: str, source: str) -> str:
        matches = re.findall(pattern, source, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError("missing or ambiguous issue-plan field")
        return matches[0].strip().strip("`")

    def section(name: str, source: str) -> str:
        return one(rf"^{name}[ \t]*\n([\s\S]*?)(?=^{name.split()[0]} |\Z)", source)

    if not re.fullmatch(r"ISSUE-PLAN-[0-9]+", plan_id) or not text.startswith("---\n"):
        raise ValueError("invalid plan identifier")
    meta, separator, content = text[4:].partition("\n---\n")
    required = {
        "status": "approved",
        "github_publication": "pending",
        "id": plan_id,
        "issue_review": "pass",
        "product_review": "pass",
    }
    for name, value in required.items():
        if one(rf"^{name}:[ \t]*(.*)$", meta) != value:
            raise ValueError("publication requires an approved, reviewed and unpublished plan")
    if not separator or one(r"^approval_basis:[ \t]*(.*)$", meta) in {"", "null", "~"}:
        raise ValueError("missing approval basis")
    if "elims-issue-id:" in content.casefold():
        raise ValueError("embedded issue marker")
    tracking = section("## Main tracking issue", content)
    title = section("### Title", tracking)
    body = section("### Body", tracking)
    if one(r"^- \*\*Stable identifier:\*\* (.*)$", body) != plan_id:
        raise ValueError("wrong tracking identifier")
    entries = [(plan_id, title, body)]
    drafts = section("## Issue drafts", content)
    for block in re.split(r"^### ", drafts, flags=re.MULTILINE)[1:]:
        heading, _, body = block.partition("\n")
        match = re.fullmatch(r"(ISSUE-[0-9]+): (.+)", heading)
        if not match:
            raise ValueError("unsupported draft heading")
        entries.append((match[1], match[2].strip(), body.strip()))
    if len(entries) < 2:
        raise ValueError("empty issue plan")
    seen: dict[str, str] = {}
    result = []
    for identifier, title, body in entries:
        if identifier in seen or not title or not title.isprintable() or title.startswith("-"):
            raise ValueError("invalid or duplicate draft")
        kind = one(r"^- \*\*Type:\*\* (.*)$", body)
        if kind not in {"leaf", "tracking"} or (identifier == plan_id and kind != "tracking"):
            raise ValueError("invalid issue type")
        parent = None
        if identifier != plan_id:
            parent = one(r"^- \*\*Parent:\*\* (.*)$", body).split()[0].strip("`")
            if seen.get(parent) != "tracking":
                raise ValueError("parent must precede child and be a tracking issue")
        raw = one(r"^- \*\*Planned labels:\*\* (.*)$", body)
        labels = tuple(label.strip().strip("`") for label in raw.split(","))
        labels = tuple(label for label in labels if label != "rdy-to-implement")
        if not all(re.fullmatch(r"(type|area|risk|workflow|impact):[a-z0-9-]+", label) for label in labels):
            raise ValueError("unexpected issue label")
        for prefix in ("type:",) if kind == "tracking" else ("type:", "risk:", "workflow:"):
            if sum(label.startswith(prefix) for label in labels) != 1:
                raise ValueError("missing or ambiguous issue labels")
        if ("type:tracking" in labels) != (kind == "tracking"):
            raise ValueError("inconsistent issue type")
        seen[identifier] = kind
        result.append(IssueDraft(identifier, title, body, parent, labels))
    return result


def publish_approved(runner: PublicationRunner, repo: str, path: Path, plan_id: str) -> None:
    """Publish a reviewed plan from trusted code. Resolve every stable marker before writing."""
    if (
        not runner.publish
        or runner.dry_run
        or path.is_symlink()
        or not path.resolve().is_relative_to(runner.root.resolve())
    ):
        raise ValueError("publication requires a trusted runner and a local plan")
    before = path.read_bytes()
    text = before.decode("utf-8").replace("\r\n", "\n")
    if redact.text(text) != text or text.count("\n## GitHub publication\n") != 1:
        raise ValueError("unsafe plan text or missing publication table")
    flow = load_flow()
    record = flow.publication_path(path)
    if record.exists() or record.is_symlink():
        raise ValueError("publication record already exists")
    if flow.protected_leaves(text):
        plan = flow.load(path)
        gate = plan.gate_record()
        if plan.status != "approved" or not gate or gate.pull_request <= 0 or path.read_bytes() != before:
            raise ValueError("protected paths require an authenticated owner review of the plan PR")
    elif flow.strict_gates() and (not flow.load(path).approved or path.read_bytes() != before):
        raise ValueError("publication requires an authenticated owner approval")
    declared = flow.read_meta(path).get("github_repository")
    if declared and declared != repo:
        raise ValueError("plan names a different repository")
    _, table = text.split("\n## GitHub publication\n")
    if re.search(r"^## |^\|\s*ISSUE-", table, re.MULTILINE):
        raise ValueError("unexpected publication table content")
    drafts = publication_drafts(text, plan_id)
    helpers = SCRIPTS.parents[1] / "04-delivery-planning-issue-publisher" / "scripts"
    command = [sys.executable, str(helpers / "github_issue.py"), "--repo", repo]
    for draft in drafts:
        response = json.loads(runner.run([*command, "--stable-id", draft.identifier], check=False))
        if response == {"status": "not-found", "matches": []}:
            continue
        matches = response.get("matches", [])
        if response.get("status") != "found" or len(matches) != 1:
            raise ValueError("ambiguous stable identifier")
        existing = matches[0]
        if existing.get("title") != draft.title or existing.get("state") != "OPEN":
            raise ValueError("existing issue requires owner reconciliation")
        marker = f"<!-- elims-issue-id: {draft.identifier} -->"
        if existing.get("body", "").strip() != f"{draft.body}\n\n{marker}":
            raise ValueError("existing issue body differs from approved text")

    listed = runner.run(["gh", "label", "list", "--repo", repo, "--limit", "1000", "--json", "name"])
    defined = {entry["name"] for entry in json.loads(listed)}
    labels = {"rdy-to-implement", *(label for draft in drafts for label in draft.labels)}
    for label in sorted(labels - defined):
        create = [sys.executable, str(helpers / "github_labels.py"), "--repo", repo, "--name", label, "--apply"]
        runner.run(create, mutation=True)

    numbers: dict[str, int] = {}
    runner.log_dir.mkdir(parents=True, exist_ok=True)
    for draft in drafts:
        body = runner.log_dir / f"{draft.identifier}.md"
        body.write_text(draft.body, encoding="utf-8")
        upsert = [*command, "--stable-id", draft.identifier, "--title", draft.title, "--body-file", str(body)]
        if draft.parent:
            upsert += ["--parent", str(numbers[draft.parent])]
        for label in draft.labels:
            upsert += ["--label", label]
        result = json.loads(runner.run([*upsert, "--apply"], mutation=True))
        issue = result["issue"]
        number = issue["number"]
        url = f"https://github.com/{repo}/issues/{number}"
        if (
            result["status"] != "applied"
            or type(number) is not int
            or number < 1
            or number in numbers.values()
            or issue["url"] != url
            or issue["title"] != draft.title
            or issue["state"] != "OPEN"
            or f"<!-- elims-issue-id: {draft.identifier} -->" not in issue["body"]
            or not set(draft.labels).issubset({label["name"] for label in issue["labels"]})
        ):
            raise ValueError("published issue verification failed")
        numbers[draft.identifier] = number

    if path.read_bytes() != before:
        raise ValueError("approved plan changed during publication")
    payload = {"plan": plan_id, "sha256": hashlib.sha256(before).hexdigest(), "repository": repo, "numbers": numbers}
    with record.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def shape_prompt(target: Any, repo: str, answers: str) -> str:
    package = f'"{target.prd.path}" "{target.spec.path}" "{target.architecture.path}" {repo}'
    text = f"""{SHAPE.command} {package}

Mode: autopilot. Shape and review the proposal only. The publisher checks whether owner approval is required.

1. If no passing product-review report covers the exact current revisions of the PRD, specification, and
   architecture result, invoke /product-reviewer in a fresh context first. The package is approved: a
   required finding that changes approved behavior is a `planning-needs-decision` question, not a rework.
   Optional findings become deferred-work candidates in the plan, never another loop.
2. Shape the plan directly in this session. Never invoke the shaper through the Skill tool.
   Give each leaf only the change factors that its own
   scope touches, and derive its workflow profile and risk from them.
3. Review it with /issue-reviewer in a fresh context and apply the review-convergence rule.
4. Stop when the plan under docs/product/issues/proposed/ has `product_review: pass` and
   `issue_review: pass`. Do not approve it, publish it, or run a script with --apply.

Verdicts: issue-plan-reviewed, planning-needs-decision, delivery-planning-blocked."""
    if answers:
        text += f"\n\nHuman answers from the planning issue, oldest first:\n\n{answers}"
    return f"{text}\n\n{AUTONOMY}"


def publish_prompt(target: Any, repo: str) -> str:
    """Return a dry-run description for callers of the original CLI."""
    return f"Publish {target.plan.ident} to {repo} with the trusted runner and do not apply `rdy-to-implement`."


def allowed_document(name: str, chapter: ChapterRun) -> bool:
    if not name.isprintable() or any(part in {"", ".", "..", ".git"} for part in name.split("/")):
        return False
    if chapter == SHAPE:
        return bool(
            re.fullmatch(
                r"docs/product/(?:issues/proposed/ISSUE-PLAN-[A-Za-z0-9_-]+|changes/CHANGE-[0-9]+/product-review(?:-handover)?)\.md",
                name,
            )
        )
    return (
        chapter.key == "feature-ch08"
        and name.startswith("docs/")
        and name.endswith(".md")
        and not name.startswith(
            ("docs/decisions/", "docs/specifications/", "docs/product/requirements/", "docs/product/issues/")
        )
    )


def job_runner(args: argparse.Namespace, root: Path, logs: Path) -> PublicationRunner:
    if args.role == "publish" or getattr(args, "dispatch_answered", False):
        return PublicationRunner(root, True, False, logs)
    from runner_session import Runner

    if args.role == "session":
        os.environ.pop(GRANT_VARIABLE, None)
        args.plugin_dir = root / ".claude/skills/sw-factory"
    return Runner(root, args.publish, args.dry_run, logs)


def job_checkout(runner: PublicationRunner, branch: str, *, planning: bool) -> None:
    """Keep the pinned workflow checkout intact while both jobs reconstruct the same tree."""
    if not re.fullmatch(r"(?:chore/no-issue-plan-prd-|integration/)[a-z0-9-]+", branch):
        raise ValueError("invalid job branch")
    base = runner.run(["git", "rev-parse", "HEAD"]).strip()
    if runner.run(["git", "rev-parse", "origin/main"]).strip() != base:
        raise ValueError("main changed during the run")
    ref = f"origin/{branch}"
    head = runner.run(["git", "rev-parse", "--verify", "--quiet", ref], check=False).strip()
    if not head and not planning:
        raise ValueError("missing integration branch")
    candidate = runner.log_dir.parent / "candidate"
    runner.run(["git", "worktree", "add", "-b", branch, str(candidate), head or base])
    runner.root = candidate
    if head:
        # Use a deterministic merge date so that the two jobs derive the same parent object.
        stamp = runner.run(["git", "show", "-s", "--format=%cI", head]).strip()
        runner.run(
            [
                "env",
                f"GIT_AUTHOR_DATE={stamp}",
                f"GIT_COMMITTER_DATE={stamp}",
                "git",
                "merge",
                "--no-edit",
                "origin/main",
            ]
        )
        paths = runner.run(["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD"]).split("\0")
        for path in filter(None, paths):
            if planning and not allowed_document(path, SHAPE):
                raise ValueError("planning branch requires review before reuse")
            if any(path == item or path.startswith(item + "/") for item in SESSION_CONTROLS):
                raise ValueError("changed session controls")


def document_job(
    args: argparse.Namespace, runner: PublicationRunner, chapter: ChapterRun, prompt: str, number: int, directory: Path
) -> str:
    head = runner.run(["git", "rev-parse", "HEAD"]).strip()
    report = runner.log_dir / f"{chapter.key}-report.md"
    if args.role == "session":
        from runner_session import export_chapter

        verdict = runner.claude(chapter, prompt, args)
        directory.parent.mkdir(parents=True, exist_ok=True)
        export_chapter(
            runner.root,
            directory,
            head,
            number,
            chapter.key,
            verdict,
            runner.handoff_stream(chapter.key),
            report.read_text(encoding="utf-8"),
            contract=chapter,
        )
        return verdict
    result = inspect_chapter(runner.root, directory, head, number, chapter.key, contract=chapter)
    runner.log_dir.mkdir(parents=True, exist_ok=True)
    report.write_text(result.report, encoding="utf-8")
    if result.patch and result.verdict in {chapter.success, "planning-needs-decision"}:
        patch = runner.log_dir / "documents.patch"
        patch.write_bytes(result.patch)
        runner.run(["git", "apply", "--index", "--", str(patch)])
        changed = runner.run(["git", "diff", "--cached", "--no-renames", "--name-only", "-z", head])
        if not all(allowed_document(name, chapter) for name in filter(None, changed.split("\0"))):
            raise ValueError("document handoff exceeds the permitted scope")
    return result.verdict


def branch_for(target: Any) -> str:
    return f"chore/no-issue-plan-{target.prd.ident.lower()}"


@dataclasses.dataclass
class Planner:
    runner: PublicationRunner
    args: argparse.Namespace
    repo: str
    flow: Any
    log: list[str] = dataclasses.field(default_factory=list)

    @property
    def root(self) -> Path:
        return self.runner.root

    def git(self, *command: str, check: bool = True) -> str:
        return self.runner.run(["git", *command], check=check)

    def checkout(self, branch: str) -> None:
        if getattr(self.args, "role", None):
            job_checkout(self.runner, branch, planning=True)
            return
        base = self.args.base
        exists = self.git("ls-remote", "--heads", "origin", branch).strip()
        if exists:
            self.git("fetch", "--quiet", "origin", branch)
            self.git("checkout", "-B", branch, f"origin/{branch}")
            merged = self.runner.run(["git", "merge", "--no-edit", base], check=False)
            if self.runner.dry_run or self.runner.last_returncode == 0:
                return
            self.git("merge", "--abort", check=False)
            raise RuntimeError(f"{branch} conflicts with {base}: {merged.strip()[:300]}")
        self.git("checkout", "-B", branch, base)

    def commit_and_push(self, branch: str, message: str, *, push: bool = True) -> None:
        if self.runner.dry_run:
            self.runner.log.append(f"planned: commit '{message}' and push {branch}")
            return
        # Only docs are committed; runner logs under artifacts/ must not count as a change.
        if self.git("status", "--porcelain", "--", "docs").strip():
            self.git("add", "-A", "--", "docs")
            self.git("commit", "-m", message)
        if push:
            self.runner.run(["git", "push", "-u", "origin", branch], mutation=True)

    def session(self, chapter: ChapterRun, prompt: str) -> str:
        if chapter != SHAPE:
            raise ValueError("only shaping may run a model session")
        previous = os.environ.pop(GRANT_VARIABLE, None)
        try:
            return self.runner.claude(chapter, prompt, self.args)
        finally:
            if previous is not None:
                os.environ[GRANT_VARIABLE] = previous

    def refresh(self, prd_id: str) -> Any:
        target = next((t for t in self.flow.planning_targets(self.root) if t.prd.ident == prd_id), None)
        return target

    # ------------------------------------------------------------------ planning issue

    def planning_issue(self, prd_id: str) -> dict[str, Any] | None:
        if self.runner.dry_run:
            return None
        listing = ["gh", "issue", "list", "--repo", self.repo, "--label", PLANNING_LABEL, "--state", "open"]
        output = self.runner.run([*listing, "--json", "number,body,url", "--limit", "50"], check=False)
        try:
            issues = json.loads(output or "[]")
        except json.JSONDecodeError:
            return None
        return next((i for i in issues if f"<!-- elims-planning: {prd_id} -->" in str(i.get("body"))), None)

    def answers(self, number: int) -> str:
        """Return the gate owners' answers and record that this run took them."""
        if self.runner.dry_run:
            return ""
        comments = issue_comments(self.runner, self.repo, number)
        kept = [
            f"- {c.get('user', {}).get('login', 'human')} ({c.get('created_at', '')}): {str(c.get('body')).strip()}"
            for c in comments
            if is_answer(c)
        ]
        if kept and comments and is_answer(comments[-1]):
            run = os.environ.get("GITHUB_RUN_ID")
            text = "Planning restarted with your answers" + (f" (run {run})" if run else "") + f".\n\n{RUNNER_MARKER}"
            note = ["gh", "issue", "comment", str(number), "--repo", self.repo, "--body", text]
            self.runner.run(note, mutation=True, check=False)
        return "\n".join(kept)

    def ask(self, target: Any, report: str) -> str:
        """Open or update the planning issue with the session's questions."""
        match = re.search(r"^## Questions\s*\n(.*?)(?=^## |^VERDICT:|\Z)", report, re.DOTALL | re.MULTILINE)
        questions = redact.text((match.group(1) if match else report).strip())[:50000]
        body = (
            f"Planning of **{target.prd.ident}** stopped for a decision that the agents may not take alone.\n\n"
            f"## Questions\n\n{questions}\n\n"
            "Answer in a comment (for example `Q1: option B`). Your comment starts the planning workflow "
            f"again.\n\n<!-- elims-planning: {target.prd.ident} -->\n{RUNNER_MARKER}\n"
        )
        path = self.runner.log_dir / "planning-issue.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(redact.text(body), encoding="utf-8")
        existing = self.planning_issue(target.prd.ident)
        if existing:
            command = ["gh", "issue", "edit", str(existing["number"]), "--repo", self.repo, "--body-file", str(path)]
            self.runner.run(command, mutation=True)
            note = self.runner.log_dir / "planning-comment.md"
            if not self.runner.dry_run:
                note.write_text(f"New questions are in the issue description.\n\n{RUNNER_MARKER}\n", encoding="utf-8")
            comment = ["gh", "issue", "comment", str(existing["number"]), "--repo", self.repo]
            self.runner.run([*comment, "--body-file", str(note)], mutation=True)
            return str(existing["url"])
        create_label = ["gh", "label", "create", PLANNING_LABEL, "--repo", self.repo, "--color", "D93F0B"]
        self.runner.run([*create_label, "--description", "ELIMS planning needs a decision"], mutation=True, check=False)
        title = f"ELIMS planning: {target.prd.ident} needs your decision"
        create = ["gh", "issue", "create", "--repo", self.repo, "--title", title, "--label", PLANNING_LABEL]
        return self.runner.run([*create, "--body-file", str(path)], mutation=True).strip()

    def close_planning_issue(self, prd_id: str, text: str) -> None:
        existing = self.planning_issue(prd_id)
        if existing:
            comment = f"{text}\n\n{RUNNER_MARKER}"
            command = ["gh", "issue", "close", str(existing["number"]), "--repo", self.repo, "--comment", comment]
            self.runner.run(command, mutation=True, check=False)

    # ------------------------------------------------------------------ pull request

    def merge(self, branch: str, title: str, body: str) -> str:
        """Open the plan pull request, wait for CI on its head, and merge it."""
        if self.runner.dry_run or not self.runner.publish:
            self.runner.log.append(f"planned: pull request '{title}' from {branch}, wait for CI, squash-merge")
            return "planned"
        listed = self.runner.run(
            ["gh", "pr", "list", "--repo", self.repo, "--head", branch, "--state", "open", "--json", "number,url"]
        )
        pulls = json.loads(listed or "[]")
        if pulls:
            url = str(pulls[0]["url"])
        else:
            create = ["gh", "pr", "create", "--repo", self.repo, "--base", self.args.base.removeprefix("origin/")]
            url = self.runner.run([*create, "--head", branch, "--title", title, "--body", body], mutation=True).strip()
        head = self.git("rev-parse", "HEAD").strip()
        conclusion = wait_for_ci(self.runner, self.repo, head, self.args.ci_attempts, self.args.ci_interval)
        if conclusion != "success":
            return f"ci-{conclusion}: {url}"
        self.runner.run(["gh", "pr", "merge", "--squash", "--match-head-commit", head, url], mutation=True, check=False)
        if self.runner.last_returncode == 0:
            return f"merged: {url}"
        return f"merge-refused: {url} {self.runner.last_stderr.strip()[:200]}"

    # ------------------------------------------------------------------ stages

    def plan(self, target: Any) -> str:
        prd_id = target.prd.ident
        branch = branch_for(target)
        role = getattr(self.args, "role", None)
        if role == "publish" and self.args.session_result != "success":
            self.ask(target, "The planning job failed. Review the run before retrying.")
            return f"{prd_id}: error: planning job failed"
        self.checkout(branch)
        target = self.refresh(prd_id) or target
        issue = self.planning_issue(prd_id)
        answers = self.answers(int(issue["number"])) if issue else ""

        if role == "session" and target.stage != "shape":
            return f"{prd_id}: no shaping required"
        if target.stage == "shape":
            prompt = shape_prompt(target, self.repo, answers)
            if role:
                verdict = document_job(
                    self.args, self.runner, SHAPE, prompt, int(prd_id.split("-")[-1]), self.args.artifact / prd_id
                )
                if role == "session":
                    return f"{prd_id}: handoff prepared"
                if verdict not in {SHAPE.success, "planning-needs-decision"}:
                    self.ask(target, f"The shaping job stopped with {verdict}. Review the run before retrying.")
                    return f"{prd_id}: shape {verdict}"
                changed = self.git("diff", "--cached", "--no-renames", "--name-only", "-z", "HEAD")
                for name in filter(None, changed.split("\0")):
                    if not name.startswith("docs/product/issues/proposed/") or name.endswith("-issue-review.md"):
                        continue
                    meta = self.flow.read_meta(self.root / name)
                    if (
                        meta.get("status") != "proposed"
                        or meta.get("related_prd") != prd_id
                        or meta.get("approved_by")
                        or meta.get("approved_at")
                        or meta.get("approval_basis")
                        or meta.get("github_publication") != "pending"
                    ):
                        raise ValueError("a shaping session cannot approve, publish or replace a different plan")
                refreshed = self.refresh(prd_id)
                if verdict == SHAPE.success and (not refreshed or refreshed.stage != "approve"):
                    raise ValueError("the session did not produce a proposed plan")
            else:
                verdict = self.session(SHAPE, prompt)
            self.commit_and_push(branch, f"docs(repository): plan {prd_id} (planning runner)")
            if verdict == "planning-needs-decision":
                report = (self.runner.log_dir / f"{SHAPE.key}-report.md").read_text(encoding="utf-8")
                url = self.ask(target, report)
                return f"{prd_id}: waiting for your decision ({url})"
            if verdict != SHAPE.success:
                return f"{prd_id}: shape {verdict}"
            if self.runner.dry_run:
                self.runner.log.append("planned: approve-plan <reviewed plan>, then the publication session")
                target = dataclasses.replace(target, stage="dry-run")
            refreshed = target if self.runner.dry_run else self.refresh(prd_id)
            if refreshed is None or refreshed.stage not in {"approve", "dry-run"}:
                stage = refreshed.stage if refreshed else "missing"
                return f"{prd_id}: shape returned {verdict} but the plan is at stage {stage}"
            target = refreshed

        if target.stage == "approve":
            if target.plan is None:
                raise RuntimeError(f"{prd_id}: no issue plan to approve")
            if self.flow.plan_needs_owner(target.plan):
                message = (
                    f"Owner approval required for {target.plan.ident} on {branch}. "
                    "Prepare the final plan with /approve --gate-pr, obtain a review of the exact head, "
                    "then resume planning. Do not grant policy approval."
                )
                if self.runner.publish and not self.runner.dry_run:
                    self.ask(target, message)
                return f"{prd_id}: {message}"
            today = dt.date.today().isoformat()
            change = self.flow.plan_policy_approval(target.plan.path, self.root, today)
            if self.runner.dry_run:
                self.runner.log.append(f"planned: approve-plan {target.plan.ident} ({change.fields['approval_basis']})")
            else:
                self.runner.log += self.flow.apply_approval([change], self.root)
            # Keep the approval local until the verified mapping is complete. Retry from the proposed plan.
            self.commit_and_push(branch, f"docs(repository): approve {target.plan.ident} by policy", push=not role)
            target = self.refresh(prd_id) or target
            if self.runner.dry_run:
                target = dataclasses.replace(target, stage="publish")

        if target.stage == "publish":
            if self.runner.dry_run:
                self.runner.log.append("planned: Mode: autopilot publication by the trusted runner")
            elif not self.runner.publish:
                return f"{prd_id}: publication requires --publish"
            else:
                publish_approved(self.runner, self.repo, target.plan.path, target.plan.ident)
            self.commit_and_push(branch, f"docs(repository): record the GitHub issues of {prd_id}")
            if not self.runner.dry_run and self.refresh(prd_id) is not None:
                return f"{prd_id}: the publisher returned {verdict} but the plan is not recorded as published"

        plan_id = target.plan.ident if target.plan else prd_id
        body = (
            f"The planning runner reviewed, planned, and published {prd_id} ({plan_id}).\n\n"
            "The plan retains its recorded approval basis (`approval_basis`). "
            "When this pull request merges, the label-wave workflow labels the first leaf."
        )
        result = self.merge(branch, f"docs(repository): plan and publish {plan_id}", body)
        if result.startswith(("merged", "planned")):
            self.close_planning_issue(prd_id, f"Planning finished: {result}.")
            return f"{prd_id}: published ({result})"
        return f"{prd_id}: published, pull request not merged ({result})"


def is_answer(comment: dict[str, Any]) -> bool:
    body = comment.get("body")
    return isinstance(body, str) and bool(body.strip()) and RUNNER_MARKER not in body and comment_author(comment)


def issue_comments(runner: PublicationRunner, repo: str, number: int) -> list[dict[str, Any]]:
    output = runner.run(["gh", "api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100"])
    # An outsider cannot suppress an answer by posting last. Only a trusted
    # acknowledgement can mark the latest answer as already consumed.
    return [
        c
        for c in comment_pages(json.loads(output or "[]"))
        if is_answer(c) or (RUNNER_MARKER in str(c.get("body")) and comment_author(c, allow_automation=True))
    ]


def dispatch_answered(runner: PublicationRunner, repo: str) -> list[str]:
    """Start the planning workflow for each planning issue whose last comment is a gate owner's answer."""
    listing = ["gh", "issue", "list", "--repo", repo, "--label", PLANNING_LABEL, "--state", "open"]
    issues = json.loads(runner.run([*listing, "--json", "number,body", "--limit", "50"]) or "[]")
    started = []
    for issue in issues:
        found = TARGET_MARKER.search(str(issue.get("body")))
        comments = issue_comments(runner, repo, int(issue["number"]))
        if found and comments and is_answer(comments[-1]):
            dispatch = ["gh", "workflow", "run", "elims-planning.yml", "--repo", repo, "-f", f"prd={found.group(1)}"]
            runner.run(dispatch, mutation=True)
            started.append(f"#{issue['number']} {found.group(1)}")
    return started


def wait_for_ci(runner: PublicationRunner, repo: str, sha: str, attempts: int, interval: int) -> str:
    """Wait for the CI workflow on ``sha``; return its conclusion or ``timed-out``."""
    for _ in range(attempts):
        query = ["gh", "api", "--method", "GET", f"repos/{repo}/actions/workflows/ci.yml/runs"]
        query += ["-f", "event=pull_request", "-f", f"head_sha={sha}", "-f", "per_page=10"]
        query += ["--jq", '.workflow_runs[0] | if .status == "completed" then .conclusion else "" end']
        output = runner.run(query, check=False).strip()
        if output:
            return output
        time.sleep(interval)
    return "timed-out"


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.allow_abbrev = False
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--prd", help="plan only this PRD identifier")
    parser.add_argument(
        "--dispatch-answered", action="store_true", help="restart planning for answered planning issues, then stop"
    )
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--publish", action="store_true", help="push, publish, open and merge the plan PR")
    parser.add_argument("--dry-run", action="store_true", help="print every step without running Claude or git")
    parser.add_argument("--max-turns", type=int, default=300)
    parser.add_argument("--permission-mode", default=os.environ.get("ELIMS_AFK_PERMISSION_MODE", "auto"))
    parser.add_argument(
        "--model",
        default=os.environ.get("ELIMS_AFK_MODEL_PLANNING") or os.environ.get("ELIMS_AFK_MODEL") or None,
        help="model of the planning sessions (default: ELIMS_AFK_MODEL_PLANNING, else ELIMS_AFK_MODEL)",
    )
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/afk-planning"))
    parser.add_argument("--ci-attempts", type=int, default=70)
    parser.add_argument("--ci-interval", type=int, default=30)
    parser.add_argument("--role", choices=("session", "publish"))
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--session-result", default="failure")
    args = parser.parse_args(argv)
    if args.role and (args.publish or args.dry_run or args.dispatch_answered or not args.artifact):
        parser.error("incompatible split planning options")
    root = args.root.resolve()
    flow = load_flow()
    _, _, repo = flow.project_config(root)
    runner = job_runner(args, root, (root / args.log_dir).resolve())
    planner = Planner(runner, args, repo, flow)
    if args.role == "session" and (args.artifact.exists() or args.artifact.is_symlink()):
        raise ValueError("a new handoff directory is required")

    if args.dispatch_answered:
        runner.publish = not args.dry_run
        started = dispatch_answered(runner, repo)
        print(json.dumps(redact.data({"started": started, "log": runner.log}), indent=2))
        return 0

    prd_id = args.prd
    if not args.dry_run and not args.role:
        runner.run(["git", "fetch", "--quiet", "origin", args.base.removeprefix("origin/")])

    targets = [t for t in flow.planning_targets(root) if prd_id in (None, t.prd.ident)]
    outcomes = []
    for target in targets:
        if not re.fullmatch("PRD-[0-9]+", target.prd.ident):
            raise ValueError("invalid product identifier")
        runner.root = root
        runner.log_dir = root / args.log_dir / target.prd.ident
        if args.role:
            runner.log_dir = Path(os.environ["RUNNER_TEMP"]) / target.prd.ident / "logs"
            runner.log_dir.parent.mkdir(parents=True, exist_ok=True)
        try:
            outcomes.append(planner.plan(target))
        except redact.RedactionError:
            raise
        except (RuntimeError, ValueError, OSError, flow.FlowError) as error:
            if args.role == "publish":
                planner.ask(target, "The plan handoff or publication failed. Review the workflow run.")
            outcomes.append(f"{target.prd.ident}: error: {error}")
        if not args.dry_run and not args.role:
            runner.run(["git", "checkout", "--quiet", "--detach", args.base], check=False)
    if not targets:
        outcomes.append("no approved package is waiting for planning")
    if args.role == "session":
        from afk_delivery import release_handoff

        if any(": error" in item for item in outcomes):
            return 1
        if args.artifact.is_symlink():
            raise ValueError("unsafe artifact directory")
        args.artifact.mkdir(parents=True, exist_ok=True)
        expected = {target.prd.ident for target in targets}
        for folder in args.artifact.iterdir():
            if folder.is_symlink() or not folder.is_dir() or folder.name not in expected:
                raise ValueError("unexpected planning output")
        (args.artifact / "complete.txt").write_text("complete\n", encoding="utf-8")
        return release_handoff()
    if not args.role and targets:
        runner.finish_uploads()
    summary = redact.data({"outcomes": outcomes, "log": runner.log})
    print(json.dumps(summary, indent=2))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write("### ELIMS planning\n\n" + "\n".join(f"- {line}" for line in summary["outcomes"]) + "\n")
    markers = (": error", " blocked", "session-", ": shape ", "not merged", "not recorded")
    failed = [o for o in outcomes if any(marker in o for marker in markers)]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
