"""Print the review anchor (base commit and content tree) for a change under review.

The anchor identifies the exact content that a reviewer, verifier, or validator
examined. Two anchors are equal only when the base and the full file content
are equal. A working tree and a commit that contain the same files produce the
same tree identifier, so the anchor survives committing the change.

Paths in ``EXCLUDED_PATHS`` are left out of every anchor. They hold delivery
evidence that the runner or the agents record after a review: the traceability
matrix, which records anchors, and the learning observations, which the
delivery runner commits after each chapter. Including them would make
recording that evidence change the anchor.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXCLUDED_PATHS = ("docs/product/traceability", ".claude/learning/observations")


def git(*args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(  # noqa: S603 - arguments are passed without a shell
        ["git", *args],  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
        cwd=cwd,
        env=env,
    )
    if result.returncode:
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "git failed")
    return result.stdout.strip()


def anchored_tree_id(root: Path, revision: str, *, include_working_tree: bool) -> str:
    """Return the tree identifier of ``revision``, optionally with the working tree, without excluded paths."""
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        git("read-tree", revision, cwd=root, env=env)
        if include_working_tree:
            git("add", "-A", cwd=root, env=env)
        git("rm", "-r", "--cached", "--quiet", "--ignore-unmatch", "--", *EXCLUDED_PATHS, cwd=root, env=env)
        return git("write-tree", cwd=root, env=env)


def session_changes(root: Path, reference: str) -> list[str]:
    """Include both rename endpoints, index-only edits and evidence omitted by review anchors."""
    paths = set()
    for args in (
        ("diff", "--name-only", "--no-renames", "-z", reference, "HEAD", "--"),
        ("diff", "--name-only", "--no-renames", "-z", "--cached", reference, "--"),
        ("diff", "--name-only", "--no-renames", "-z", reference, "--"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    ):
        raw = subprocess.check_output(["git", *args], cwd=root)  # noqa: S603, S607
        paths.update(os.fsdecode(name) for name in raw.split(b"\0") if name)
    return sorted(paths)


def main() -> int:
    parser = argparse.ArgumentParser(description="Print the review anchor for a working tree or commit.")
    parser.add_argument("--base", required=True, help="Revision the change is measured against, such as origin/main")
    parser.add_argument("--head", help="Commit to anchor. Default: the current working tree")
    parser.add_argument("--review-start", help="Trusted commit at the start of an isolated read-only review")
    args = parser.parse_args()

    root = Path(git("rev-parse", "--show-toplevel"))
    base = git("rev-parse", "--verify", f"{args.base}^{{commit}}", cwd=root)
    if args.review_start:
        if args.head:
            parser.error("--review-start requires the actual reviewer worktree")
        reference = git("rev-parse", "--verify", "--end-of-options", f"{args.review_start}^{{commit}}", cwd=root)
        if git("rev-parse", "HEAD", cwd=root) != reference:
            raise SystemExit("review-invalid: reviewer HEAD changed")
        changed = session_changes(root, reference)
        if changed:
            raise SystemExit("review-invalid: " + json.dumps(changed))
    if args.head:
        source = git("rev-parse", "--verify", f"{args.head}^{{commit}}", cwd=root)
        tree = anchored_tree_id(root, source, include_working_tree=False)
    else:
        source = "working-tree"
        tree = anchored_tree_id(root, "HEAD", include_working_tree=True)
    print(json.dumps({"base": base, "source": source, "tree": tree}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
