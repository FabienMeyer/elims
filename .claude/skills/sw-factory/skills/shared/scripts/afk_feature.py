"""Finish an ELIMS feature: one pull request and one human acceptance for the whole plan.

In feature mode every leaf of a plan merges into the plan's integration branch
(``integration/<tracking>-<slug>``). When the last leaf closes as completed,
the ELIMS feature workflow starts this runner. It:

1. merges ``main`` into the integration branch so the feature tests against the
   current product (a conflict stops the runner and asks for a person);
2. decides whether the feature needs human acceptance: the package profile and
   factors, or any leaf, can require it (``feature_acceptance_required``);
3. when acceptance is required, prepares Chapter 8 once for the whole feature
   in a headless /human-acceptance-orchestrator session;
4. pushes the integration branch and opens the feature pull request to ``main``;
5. when no acceptance is required, adds ``auto-merge``. Otherwise the owner runs
   the plan, records the result with /acceptance-result-recorder, and runs
   ``/accept <feature pull request>``. The merge workflow then merges the feature
   with a merge commit, so Release Please sees every leaf commit.

``--check`` only reports whether the plan of ``--issue`` is ready to finish.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
for import_root in (SCRIPTS, SHARED):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

import learn  # noqa: E402
import redact  # noqa: E402
from afk_delivery import load_flow  # noqa: E402
from afk_planning import document_job, job_checkout, job_runner  # noqa: E402
from runner_gates import ChapterRun  # noqa: E402
from runner_publication import PublicationRunner  # noqa: E402
from workflow_policy import FEATURE_MODE, MERGE_LABEL, effective_policy, feature_acceptance_required  # noqa: E402

PR_SCOPES = frozenset(
    {"frontend", "backend", "database", "cli", "com", "instruments", "utils", "docs", "infra", "ci", "security"}
)

ACCEPTANCE = ChapterRun(
    "feature-ch08",
    "/human-acceptance-orchestrator",
    "ready-for-human-acceptance",
    ("ready-for-human-acceptance", "human-acceptance-blocked"),
    browser=True,
    fresh_evidence=True,
)


def package_factors(root: Path, plan: Any) -> tuple[str, list[str]]:
    """Return the package profile and factors from the plan and its change brief (missing fails closed)."""
    profile = str(plan.meta.get("workflow_profile") or "critical")
    factors: list[str] = []
    brief = plan.meta.get("related_change_brief")
    path = root / str(brief) if brief else None
    if path and path.is_file():
        text = path.read_text(encoding="utf-8")
        block = re.search(r"^factors:\s*\n((?:\s+-\s+.+\n)+)", text, re.MULTILINE)
        if block:
            factors = [line.split("-", 1)[1].strip() for line in block.group(1).splitlines() if "-" in line]
    return profile, factors


def feature_scope(leaves: list[dict[str, Any]]) -> str:
    scopes = collections.Counter(str(leaf["scope"]) for leaf in leaves if leaf["scope"] in PR_SCOPES)
    return scopes.most_common(1)[0][0] if scopes else "repository"


def acceptance_prompt(graph: Any, leaves: list[dict[str, Any]], tracking_url: str, base: str) -> str:
    first = leaves[0]
    package = f'"{tracking_url}" "{first["prd"]}" "{first["specification"]}" "{first["architecture"]}"'
    evidence = "\n".join(
        f"- #{leaf['issue']} {leaf['title']}: docs/product/traceability/ISSUE-{leaf['issue']}-ch06-assessment.json, "
        f"docs/product/traceability/ISSUE-{leaf['issue']}-ch07-assessment.json"
        for leaf in leaves
    )
    return f"""{ACCEPTANCE.command} {package}

Mode: feature acceptance. The target is the main tracking issue of {graph.plan.ident}, not one leaf. Every leaf
of the plan is merged into the integration branch {base} with Chapter 6 high/pass and Chapter 7 pass evidence.
A leaf with Chapter 6 medium/escalate has an ISSUE-<number>-limitations.json file in the same directory, in which
the human accepted its limitations: list those limitations in the plan.

{evidence}

Prepare one human E2E acceptance plan for the complete feature on the current head of {base}. Cover every
acceptance criterion of the specification that needs a person, and the threat-model and rollback checks that
the package profile requires. Bind the plan to the tracking issue number and say that the receipt names the
tracking issue and the exact head commit of the feature pull request. Never simulate the human.

Run autonomously. No human is present, and permission prompts are refused. The runner owns commits, pushes,
pull requests, labels, and Project status: do not run them.

End your final response with exactly one line: VERDICT: <verdict>"""


def finish(args: argparse.Namespace, runner: PublicationRunner, flow: Any, graph: Any, repo: str) -> str:
    tracking = flow.tracking_number(graph)
    branch = flow.integration_branch(graph)
    if args.dry_run:
        leaves = [flow.resolve_leaf(runner.root, n, dry_issue(n)) for n in flow.leaf_numbers(graph)]
    else:
        leaves = [flow.resolve_leaf(runner.root, n) for n in flow.leaf_numbers(graph)]
        listing = ["gh", "pr", "list", "--repo", repo, "--head", branch, "--state", "all"]
        pulls = json.loads(runner.run([*listing, "--json", "number,state,url"]) or "[]")
        done = next((p for p in pulls if p["state"] in {"OPEN", "MERGED"}), None)
        if done:
            return f"feature pull request already {done['state'].lower()}: {done['url']}"

    profile, factors = package_factors(runner.root, graph.plan)
    role = getattr(args, "role", None)
    if role == "publish" and args.session_result != "success":
        return note(runner, repo, tracking, "Feature session failed. Review the run before retrying.")
    if role:
        job_checkout(runner, branch, planning=False)
    else:
        runner.run(["git", "fetch", "--quiet", "origin", branch, args.base.removeprefix("origin/")])
        runner.run(["git", "checkout", "-B", branch, f"origin/{branch}"])
        runner.run(["git", "merge-base", "--is-ancestor", args.base, "HEAD"], check=False)
        if not runner.dry_run and runner.last_returncode != 0:
            runner.run(["git", "merge", "--no-edit", args.base], check=False)
            if runner.last_returncode != 0:
                runner.run(["git", "merge", "--abort"], check=False)
                return note(
                    runner, repo, tracking, f"`{branch}` conflicts with `main`. Merge `main` into it, then re-run."
                )

    if not args.dry_run:
        paths = runner.run(["git", "diff", "--no-renames", "--name-only", "-z", args.base, "HEAD", "--"]).split("\0")
        paths = learn.candidate_paths(runner.root, paths, flow.leaf_numbers(graph), args.base)
        profile, factors = effective_policy(profile, factors, paths)
    leaf_policy = [({f"risk:{leaf['risk']}"}, str(leaf["workflow_profile"]), leaf["change_factors"]) for leaf in leaves]
    required = feature_acceptance_required(profile, factors, leaf_policy)
    if not args.dry_run and role != "session":
        flow.verify_merged_leaves(branch, flow.leaf_numbers(graph), runner.run(["git", "rev-parse", "HEAD"]).strip())
    tracking_url = f"https://github.com/{repo}/issues/{tracking}"
    if required:
        prompt = acceptance_prompt(graph, leaves, tracking_url, branch)
        if role:
            verdict = document_job(args, runner, ACCEPTANCE, prompt, tracking, args.artifact)
            if role == "session":
                return "session complete"
        else:
            verdict = runner.claude(ACCEPTANCE, prompt, args)
        if verdict != ACCEPTANCE.success:
            return note(runner, repo, tracking, f"Feature acceptance preparation stopped: `{verdict}`.")
        if not runner.dry_run and runner.run(["git", "status", "--porcelain", "--", "docs"]).strip():
            runner.run(["git", "add", "-A", "--", "docs"])
            runner.run(["git", "commit", "-m", f"docs(repository): human acceptance plan for {graph.plan.ident}"])
    if role == "session":
        args.artifact.mkdir(parents=True)
        (args.artifact / "waiver.txt").write_text("no acceptance session required\n", encoding="utf-8")
        return "session complete"
    runner.run(["git", "push", "origin", f"HEAD:refs/heads/{branch}"], mutation=True)

    title = str(graph.plan.meta.get("title") or graph.plan.ident)
    pr_title = f"feat({feature_scope(leaves)}): {title[:1].lower()}{title[1:]}"
    lines = [
        f"Closes #{tracking}",
        "",
        f"Feature delivery of {graph.plan.ident}. Each leaf below passed Chapters 5 to 7 and CI, and merged into "
        f"`{branch}`.",
        "",
        *[f"- #{leaf['issue']} {leaf['title']}" for leaf in leaves],
        "",
    ]
    if required:
        lines += [
            "**Human acceptance is required once for the whole feature.** Check out this branch, run the E2E plan "
            "that the acceptance session wrote, record the result with `/acceptance-result-recorder` (the receipt "
            f"names #{tracking} and this pull request's head commit), then run `/accept <this pull request>`. "
            "Before merge, post the receipt and approval as described in docs/operations/authentication.md."
        ]
    else:
        lines += ["No human acceptance is required. The merge workflow merges this feature after CI."]
    body = runner.log_dir / "feature-pr.md"
    if not runner.dry_run:
        body.parent.mkdir(parents=True, exist_ok=True)
        body.write_text(redact.text("\n".join(lines) + "\n"), encoding="utf-8")
    create = ["gh", "pr", "create", "--repo", repo, "--base", args.base.removeprefix("origin/"), "--head", branch]
    url = runner.run([*create, "--title", pr_title, "--body-file", str(body)], mutation=True).strip() or "planned"
    if not required:
        runner.run(["gh", "pr", "edit", branch, "--repo", repo, "--add-label", MERGE_LABEL], mutation=True)
        return f"feature pull request opened with {MERGE_LABEL}: {url}"
    note(runner, repo, tracking, f"The feature is ready for your acceptance: {url}. Run the E2E plan, then `/accept`.")
    return f"ready-for-human-acceptance: {url}"


def note(runner: PublicationRunner, repo: str, tracking: int, text: str) -> str:
    path = runner.log_dir / "feature-note.md"
    if not runner.dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(redact.text(f"**ELIMS feature:** {text}\n"), encoding="utf-8")
    runner.run(["gh", "issue", "comment", str(tracking), "--repo", repo, "--body-file", str(path)], mutation=True)
    return text


def dry_issue(number: int) -> dict[str, Any]:
    return {
        "title": f"[repository] Leaf {number}",
        "url": f"https://github.com/dry/run/issues/{number}",
        "state": "CLOSED",
        "body": "",
        "labels": [{"name": "risk:high"}],
    }


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.allow_abbrev = False
    parser.add_argument("--issue", type=int, required=True, help="a leaf or the main tracking issue of the plan")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--check", action="store_true", help="only report whether the feature is ready to finish")
    parser.add_argument("--publish", action="store_true", help="push, open the feature pull request, and comment")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-turns", type=int, default=200)
    parser.add_argument("--permission-mode", default=os.environ.get("ELIMS_AFK_PERMISSION_MODE", "auto"))
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/afk-feature"))
    parser.add_argument("--role", choices=("session", "publish"))
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--session-result", default="failure")
    args = parser.parse_args(argv)
    if args.role and (args.publish or args.dry_run or args.check or not args.artifact):
        parser.error("incompatible split feature options")
    root = args.root.resolve()
    flow = load_flow()
    _, _, repo = flow.project_config(root)

    graph = flow.plan_of_issue(root, args.issue)
    ready = False
    reason = f"#{args.issue} belongs to no published plan"
    if graph is not None:
        mode = flow.plan_mode(graph.plan)
        if mode != FEATURE_MODE:
            reason = f"{graph.plan.ident} uses {mode} mode"
        elif args.dry_run:
            ready, reason = True, "dry run"
        else:
            states = flow.issue_states(flow.leaf_numbers(graph))
            waiting = [n for n, state in states.items() if not state.get("done")]
            ready = not waiting
            reason = "every leaf is completed" if ready else f"{len(waiting)} leaf issue(s) still open"
            if ready:
                listing = ["pr", "list", "--repo", repo, "--head", flow.integration_branch(graph), "--state", "all"]
                pulls = flow.gh_json(*listing, "--json", "number,state")
                if any(pull["state"] in {"OPEN", "MERGED"} for pull in pulls):
                    ready, reason = False, "the feature pull request already exists"
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"ready={str(ready).lower()}\n")
    if args.check or not ready or graph is None:
        print(json.dumps({"issue": args.issue, "ready": ready, "reason": redact.text(reason)}))
        return 0

    log_dir = root / args.log_dir / graph.plan.ident
    if args.role:
        log_dir = Path(os.environ["RUNNER_TEMP"]) / "feature-logs"
    runner = job_runner(args, root, log_dir)
    try:
        outcome = finish(args, runner, flow, graph, repo)
        if args.role == "session":
            from afk_delivery import release_handoff

            if outcome != "session complete":
                return 1
            return release_handoff()
        if not args.role:
            runner.finish_uploads()
    except (RuntimeError, ValueError, OSError, flow.FlowError) as error:
        if args.role == "publish":
            note(runner, repo, flow.tracking_number(graph), "Feature handoff failed. Review the run before retrying.")
        outcome = f"error: {error}"
    summary = redact.data({"plan": graph.plan.ident, "outcome": outcome, "log": runner.log})
    print(json.dumps(summary, indent=2))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write(f"### ELIMS feature {summary['plan']}\n\n**{summary['outcome']}**\n")
    return 0 if outcome.startswith(("feature pull request", "ready-for-human-acceptance")) else 1


if __name__ == "__main__":
    sys.exit(main())
