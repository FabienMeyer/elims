"""Route a factory side task to the cheapest tier that can do it reliably.

Tiers, cheapest first: ``deterministic`` (Python or a CLI), ``local`` (Ollama on
this machine), ``haiku``, ``sonnet``, ``opus``. Each task kind lists the tiers it
may use. Local inference is limited to non-gating tasks, and every local answer
is validated. An invalid or unavailable local answer is never retried on a cloud
model behind the caller's back: the result says ``escalate`` and names the next
tier, and the caller decides.

    delegate.py route code-review
    delegate.py run summarize-log --input artifacts/checks/unit.log
    delegate.py run classify-failure --input failure.txt --tier local

Gating work (architecture decisions, code review, technical and security
verification, system validation, acceptance recording) has a fixed Claude tier that
matches the model in its ``SKILL.md``. ``run`` refuses it: it runs only as its
factory skill. ``run`` calls no cloud model; it answers with the Claude tier
that should take the task when the cheaper tiers cannot.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_model import DEFAULT_HOST, is_loopback, normalized_host
from run_check import extract_failures
from usage_metrics import skill_settings

TIERS = ("deterministic", "local", "haiku", "sonnet", "opus")
FAILURE_KINDS = ("assertion", "import", "syntax", "type", "lint", "timeout", "environment", "flaky-suspect", "other")
FILE_REFERENCE = re.compile(r"[\w./-]+\.(?:py|ts|tsx|js|md|toml|json|ya?ml):\d+")


@dataclass(frozen=True)
class Task:
    tiers: tuple[str, ...]
    gating: bool = False
    prompt: str = ""


TASKS: dict[str, Task] = {
    # Non-gating tasks: a cheaper tier may do them; a reviewer still checks what they feed.
    "summarize-log": Task(
        ("deterministic", "local", "haiku"),
        prompt="Summarize the failures in this check log in at most 10 lines. Quote file:line references exactly.",
    ),
    "classify-failure": Task(
        ("local", "haiku"),
        prompt="Classify this test failure. Answer with exactly one word from: " + ", ".join(FAILURE_KINDS) + ".",
    ),
    "draft-docs": Task(
        ("local", "sonnet"),
        prompt="Draft documentation for the change below. Plain Markdown. It is a draft for review.",
    ),
    "explore-code": Task(
        ("local", "haiku"),
        prompt="List the files that matter for the question below, one path per line, with one short reason each.",
    ),
}
# Gating tasks: never local; their tier is the model that the skill's frontmatter declares.
GATING_SKILLS = {
    "architecture-decision": "architecture-shaper",
    "code-review": "code-reviewer",
    "technical-verification": "technical-verifier",
    "security-verification": "security-verifier",
    "system-validation": "system-validator",
    "acceptance-recording": "acceptance-result-recorder",
}
SKILLS_DIR = Path(__file__).resolve().parents[2]
for _kind, _skill in GATING_SKILLS.items():
    TASKS[_kind] = Task((skill_settings(SKILLS_DIR, _skill)["model"],), gating=True)


class Escalate(RuntimeError):
    """The current tier cannot give a valid answer."""


def next_tier(task: Task, tier: str) -> str | None:
    later = [t for t in task.tiers if TIERS.index(t) > TIERS.index(tier)]
    return later[0] if later else None


def validate(kind: str, answer: str, source: str, root: Path) -> str:
    """Return the cleaned answer or raise ``Escalate``."""
    text = answer.strip()
    if not text:
        raise Escalate("empty answer")
    if kind == "classify-failure":
        word = text.split()[0].strip(".,:;`'\"").lower()
        if word not in FAILURE_KINDS:
            raise Escalate(f"answer {word!r} is not one of the allowed labels")
        return word
    if kind == "summarize-log":
        if len(text.splitlines()) > 15:
            raise Escalate("summary is longer than 15 lines")
        invented = [ref for ref in FILE_REFERENCE.findall(text) if ref not in source]
        if invented:
            raise Escalate(f"summary cites references that are not in the log: {', '.join(invented[:3])}")
    if kind == "explore-code":
        paths = [line.split()[0].strip("`-*") for line in text.splitlines() if line.strip()]
        missing = [p for p in paths if "/" in p and not (root / p).exists()]
        if missing:
            raise Escalate(f"answer names files that do not exist: {', '.join(missing[:3])}")
    if kind == "draft-docs":
        text = "<!-- Local model draft: review before use. -->\n" + text
    return text


def deterministic(kind: str, source: str) -> str:
    if kind == "summarize-log":
        failures = extract_failures(source.splitlines(), limit=40)
        if not failures:
            raise Escalate("no failure lines found by pattern")
        return "\n".join(failures)
    raise Escalate(f"{kind} has no deterministic implementation")


def ollama_chat(prompt: str, source: str, *, host: str, model: str, timeout: float) -> str:
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0},
        "messages": [{"role": "user", "content": f"{prompt}\n\n---\n{source}"}],
    }
    request = urllib.request.Request(  # noqa: S310 - the host is the Ollama URL, http or https only
        normalized_host(host) + "/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:  # noqa: S310
            body = json.loads(reply.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise Escalate(f"local model unavailable: {error}") from error
    return str((body.get("message") or {}).get("content") or "")


Chat = Callable[..., str]


def run(
    kind: str,
    source: str,
    *,
    tier: str | None = None,
    root: Path | None = None,
    host: str = DEFAULT_HOST,
    model: str = "qwen3-coder",
    timeout: float = 120.0,
    chat: Chat = ollama_chat,
) -> dict[str, Any]:
    task = TASKS[kind]
    root = Path.cwd() if root is None else root
    if task.gating:
        return {
            "task": kind,
            "status": "refused",
            "tier": task.tiers[0],
            "reason": "gating work runs only as its skill",
        }
    attempts: list[dict[str, str]] = []
    if tier and tier not in task.tiers:
        return {"task": kind, "status": "refused", "reason": f"{kind} may not run on {tier}"}
    if tier in {"haiku", "sonnet", "opus"}:
        # run calls no cloud model: name the requested tier for the caller to start.
        return {"task": kind, "status": "escalate", "to": tier, "attempts": attempts}
    tiers = [tier] if tier else [t for t in task.tiers if t in {"deterministic", "local"}]
    for current in tiers:
        try:
            if current == "deterministic":
                answer = deterministic(kind, source)
            elif current == "local":
                if not is_loopback(host) and os.environ.get("ELIMS_LOCAL_ONLY") == "1":
                    raise Escalate("local-only mode needs a loopback Ollama host")
                answer = validate(
                    kind, chat(task.prompt, source, host=host, model=model, timeout=timeout), source, root
                )
            return {"task": kind, "status": "done", "tier": current, "answer": answer, "attempts": attempts}
        except Escalate as reason:
            attempts.append({"tier": current, "reason": str(reason)})
    target = next_tier(task, tiers[-1]) if tiers else task.tiers[0]
    return {"task": kind, "status": "escalate", "to": target, "attempts": attempts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    route = sub.add_parser("route")
    route.add_argument("task", choices=sorted(TASKS))
    execute = sub.add_parser("run")
    execute.add_argument("task", choices=sorted(TASKS))
    execute.add_argument("--input", type=Path, required=True)
    execute.add_argument("--tier", choices=TIERS)
    execute.add_argument("--host", default=os.environ.get("OLLAMA_HOST", DEFAULT_HOST))
    execute.add_argument("--model", default=os.environ.get("ELIMS_LOCAL_MODEL", "qwen3-coder"))
    execute.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args(argv)
    if args.command == "route":
        task = TASKS[args.task]
        print(json.dumps({"task": args.task, "tiers": list(task.tiers), "gating": task.gating}))
        return 0
    source = args.input.read_text(encoding="utf-8", errors="replace")
    result = run(args.task, source, tier=args.tier, host=args.host, model=args.model, timeout=args.timeout)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "done" else 3


if __name__ == "__main__":
    sys.exit(main())
