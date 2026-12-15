"""Build the targeted context packet that an independent reviewer starts from.

A forked reviewer (``context: fork``) sees no conversation history: only its
skill text and the arguments that the orchestrator passes. This script makes
those arguments deterministic and small, so that a reviewer gets the approved
inputs and the exact change, and nothing of the implementer's reasoning:

* the approved PRD, specification, ADR or assessment, and leaf issue, each with
  its SHA-256 digest;
* the review anchor (base commit and content tree) and the head commit;
* the changed files with their added and deleted line counts;
* the evidence references (traceability matrix, check logs) as paths.

The packet holds paths and digests, not file contents or the diff text: the
reviewer reads what it needs, any other file included, with its own tools. It
must still recompute the anchor itself (``review-anchor.md``).

    review_context.py --base origin/main --leaf <leaf> --prd <path> --spec <path> \\
        --architecture <path> [--matrix <path>] [--evidence <path> ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_anchor import EXCLUDED_PATHS, anchored_tree_id, git

FORBIDDEN_NAMES = ("correction-log", "session", ".jsonl", "-report.md")


def digest(root: Path, path: str) -> dict[str, str]:
    file = root / path
    if not file.is_file():
        raise FileNotFoundError(f"approved artifact is missing: {path}")
    return {"path": path, "sha256": hashlib.sha256(file.read_bytes()).hexdigest()}


def changed_files(root: Path, base: str, head: str | None) -> list[dict[str, Any]]:
    revisions = [base, head] if head else [base]
    files = []
    for line in git("diff", "--numstat", *revisions, "--", ".", cwd=root).splitlines():
        added, deleted, path = line.split("\t", 2)
        if path.startswith(EXCLUDED_PATHS):
            continue
        files.append(
            {
                "path": path,
                "added": int(added) if added.isdigit() else None,
                "deleted": int(deleted) if deleted.isdigit() else None,
            }
        )
    if head is None:
        for path in git("ls-files", "--others", "--exclude-standard", cwd=root).splitlines():
            if not path.startswith(EXCLUDED_PATHS):
                files.append({"path": path, "added": None, "deleted": None, "untracked": True})
    return files


def build(
    root: Path,
    *,
    base: str,
    head: str | None,
    leaf: str,
    artifacts: dict[str, str],
    matrix: str | None,
    evidence: list[str],
) -> dict[str, Any]:
    for path in [*evidence, *([matrix] if matrix else [])]:
        if any(name in path for name in FORBIDDEN_NAMES):
            # Session logs and correction logs carry the implementer's reasoning; a reviewer must not start from them.
            raise ValueError(f"evidence path {path} holds agent session content; pass check logs or receipts instead")
    base_commit = git("rev-parse", "--verify", f"{base}^{{commit}}", cwd=root)
    head_commit = git("rev-parse", "--verify", f"{head}^{{commit}}", cwd=root) if head else None
    # Measure the change from the fork point, so commits that reached the base later are not listed as this leaf's.
    fork_point = git("merge-base", base_commit, head_commit or "HEAD", cwd=root)
    return {
        "leaf": leaf,
        "approved": {kind: digest(root, path) for kind, path in sorted(artifacts.items())},
        # Same fields as review_anchor.py, so the reviewer can compare its own result directly.
        "anchor": {
            "base": base_commit,
            "source": head_commit or "working-tree",
            "tree": anchored_tree_id(root, head_commit or "HEAD", include_working_tree=head_commit is None),
        },
        "fork_point": fork_point,
        "changed_files": changed_files(root, fork_point, head_commit),
        "evidence": {"traceability_matrix": matrix, "references": sorted(evidence)},
        "instructions": "Recompute the anchor before the review. Read any other file you need.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", required=True)
    parser.add_argument("--head")
    parser.add_argument("--leaf", required=True)
    parser.add_argument("--prd", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--architecture", required=True)
    parser.add_argument("--issue", help="local issue plan or leaf issue file")
    parser.add_argument("--matrix")
    parser.add_argument("--evidence", nargs="*", default=[])
    parser.add_argument("--output", type=Path, help="write the packet here as well as to stdout")
    args = parser.parse_args(argv)
    artifacts = {"prd": args.prd, "specification": args.spec, "architecture": args.architecture}
    if args.issue:
        artifacts["issue"] = args.issue
    try:
        packet = build(
            args.root,
            base=args.base,
            head=args.head,
            leaf=args.leaf,
            artifacts=artifacts,
            matrix=args.matrix,
            evidence=args.evidence,
        )
    except (FileNotFoundError, ValueError, SystemExit) as error:
        print(f"review context: {error}", file=sys.stderr)
        return 1
    text = json.dumps(packet, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
