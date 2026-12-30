"""PreToolUse guard that enforces ELIMS delivery gates on shell commands.

Claude Code runs this hook before every Bash or PowerShell tool call. The hook
reads the tool input from stdin and prints a permission decision:

- ``deny``: the action is never an agent action in the ELIMS workflow, such as
  merging a pull request, force-pushing, pushing to the default branch, or
  changing the ``rdy-to-implement`` or ``auto-merge`` gate label directly.
- ``ask``: the action mutates GitHub or a remote and needs explicit human
  authorization, such as ``git push``, ``gh pr create``, or a bundled script
  run with ``--apply`` or ``--publish``. In a headless run with no human, the call is refused.
- ``allow``: the planning runner started this session with the publication
  grant (``ELIMS_AUTOPILOT_GRANT=publish:<owner/repository>``) and the command
  is one publisher script run with ``--apply`` against that repository. The
  grant never covers gate labels on issues, pull requests, merges, or pushes.
- no output: the command is not gated.

The guard is a deterministic backstop for the skill instructions, not a
sandbox. It inspects command text and cannot observe subprocesses inside arbitrary programs.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import DEFAULT_BRANCHES, GATE_LABELS, MERGE_LABEL, READY_LABEL  # noqa: E402

MAX_NESTING = 3

GRANT_VARIABLE = "ELIMS_AUTOPILOT_GRANT"
PUBLISHER_SCRIPTS = frozenset({"github_issue.py", "github_labels.py"})

SHELL_WRAPPERS = frozenset({"bash", "sh", "zsh", "pwsh", "powershell", "cmd"})
SHELL_COMMAND_FLAGS = frozenset({"-c", "-command", "/c", "-encodedcommand"})
PREFIX_WORDS = frozenset({"if", "then", "elif", "else", "while", "until", "do", "{", "!", "&"})
WRAPPER_ARGS = {
    "sudo": {"-u", "--user"},
    "command": set(),
    "exec": {"-a"},
    "nohup": set(),
    "time": {"-o"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n"},
    "setsid": set(),
    "xargs": {"-n", "-I"},
    "stdbuf": {"-o", "-i", "-e"},
}
# RTK (optional, see external_tools.py) runs its argument as a command: `rtk git push`, `rtk run gh ...`.
RTK_RUNNERS = frozenset({"run", "bypass", "proxy", "err", "test", "summary"})
RTK_OPTIONS_WITH_VALUE = frozenset({"--shell"})
RTK_COMMAND_FLAGS = frozenset({"-c", "--command"})

GIT_OPTIONS_WITH_VALUE = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"})
GH_OPTIONS_WITH_VALUE = frozenset({"-R", "--repo", "--hostname"})

# Script flags that mutate GitHub.
GATED_FLAGS = frozenset({"--apply", "--publish"})

GH_API_FIELD_FLAGS = frozenset({"-f", "-F", "--field", "--raw-field", "--input"})

# gh subcommands that never belong to an agent in the ELIMS workflow.
GH_DENY = {
    ("pr", "merge"): "Merging is a separate human gate. Merge the pull request yourself.",
    ("issue", "delete"): "Deleting an issue is irreversible and outside the ELIMS workflow.",
    ("issue", "transfer"): "Transferring an issue is outside the ELIMS workflow.",
    ("repo", "delete"): "Deleting a repository is outside the ELIMS workflow.",
    ("repo", "archive"): "Archiving a repository is outside the ELIMS workflow.",
    ("repo", "rename"): "Renaming a repository is outside the ELIMS workflow.",
    ("release", "delete"): "Deleting a release is outside the ELIMS workflow.",
    ("secret", "set"): "Secrets must be managed by a human in GitHub settings.",
    ("secret", "delete"): "Secrets must be managed by a human in GitHub settings.",
    ("variable", "set"): "Actions variables must be managed by a human in GitHub settings.",
    ("variable", "delete"): "Actions variables must be managed by a human in GitHub settings.",
    ("auth", "token"): "Printing a GitHub token would expose a credential in the transcript.",
}

# gh subcommands that mutate GitHub and need explicit human authorization.
GH_ASK = {
    "pr": {"create", "edit", "ready", "close", "reopen", "comment", "review", "lock", "unlock", "update-branch"},
    "issue": {"create", "edit", "close", "reopen", "comment", "lock", "unlock", "pin", "unpin", "develop"},
    "label": {"create", "edit", "delete", "clone"},
    "release": {"create", "edit", "upload"},
    "project": {
        "create",
        "edit",
        "close",
        "delete",
        "copy",
        "link",
        "unlink",
        "mark-template",
        "field-create",
        "field-delete",
        "item-add",
        "item-archive",
        "item-create",
        "item-delete",
        "item-edit",
    },
    "repo": {"create", "edit", "fork", "sync", "set-default"},
    "workflow": {"run", "enable", "disable"},
    "run": {"rerun", "cancel", "delete"},
    "ruleset": {"create", "edit", "delete"},
}

GIT_FORCE_FLAGS = frozenset({"-f", "--force", "--mirror", "--delete", "-d", "--prune", "--force-if-includes"})

Decision = tuple[str, str]


def tokenize(command: str) -> list[str] | None:
    """Split a command into words and shell operators. Return None if unparseable."""
    text = command.replace("`\r\n", " ").replace("`\n", " ").replace("\r\n", "\n").replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return None


def segments(tokens: list[str]) -> Iterator[list[str]]:
    """Yield the simple commands between shell operators such as ``&&`` and ``|``."""
    current: list[str] = []
    for word in tokens:
        if word and all(character in "();<>|&" for character in word):
            if current:
                yield current
            current = ["&"] if word == "&" else []
            continue
        current.append(word)
    if current:
        yield current


def program_name(word: str) -> str:
    name = re.split(r"[\\/]", word)[-1].lower()
    return name.removesuffix(".exe")


def strip_prefix(words: list[str]) -> list[str]:
    """Remove environment assignments and wrapper words before the program name."""
    index = 0
    while index < len(words):
        word = words[index]
        wrapper = program_name(word)
        if wrapper in WRAPPER_ARGS:
            index += 1
            while index < len(words) and words[index].startswith("-"):
                option = words[index]
                index += 1
                if option == "--":
                    break
                if option in WRAPPER_ARGS[wrapper]:
                    index += 1
                elif wrapper == "stdbuf" and re.fullmatch(r"-[oie]\d+", option):
                    continue
                elif option not in {"-p", "-E", "-H", "-v"}:
                    return words[index - 1 :]
            if wrapper == "timeout":
                index += 1
            continue
        if wrapper == "env":
            if index + 1 < len(words) and words[index + 1].startswith("-"):
                break
            index += 1
            continue
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", word) or word.lower() in PREFIX_WORDS:
            index += 1
            continue
        break
    return words[index:]


def skip_options(words: list[str], with_value: frozenset[str]) -> list[str]:
    """Remove leading global options so that the subcommand comes first."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index].split("=", 1)[0]
        index += 2 if option in with_value and "=" not in words[index] else 1
    return words[index:]


def mentions_ready_label(words: list[str]) -> bool:
    return any(label in word for word in words for label in GATE_LABELS)


def label_reason() -> str:
    return (
        f"`{READY_LABEL}` and `{MERGE_LABEL}` are gate labels. Only the issue publisher, the label-wave "
        "workflow, the AFK delivery runner, or `flow.py accept` may apply them, after human approval."
    )


def current_branch() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],  # noqa: S607 - git is resolved from PATH
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            cwd=os.environ.get("CLAUDE_PROJECT_DIR") or None,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def check_git(args: list[str]) -> Decision | None:
    args = skip_options(args, GIT_OPTIONS_WITH_VALUE)
    if not args or args[0] != "push":
        return None
    push_args = args[1:]
    for word in push_args:
        option = word.split("=", 1)[0]
        if option in GIT_FORCE_FLAGS or option.startswith("--force-with-lease"):
            return "deny", f"`git push {word}` can rewrite or delete remote history. Run it yourself if it is intended."
    positional = [word for word in push_args if not word.startswith("-")]
    refspecs = positional[1:]
    for refspec in refspecs:
        if refspec.startswith(("+", ":")):
            return "deny", f"Refspec `{refspec}` force-updates or deletes a remote branch."
        target = refspec.split(":")[-1].removeprefix("refs/heads/")
        if target in DEFAULT_BRANCHES:
            return "deny", f"Pushing to `{target}` bypasses the pull-request gate. Push a work branch instead."
    if not refspecs:
        branch = current_branch()
        if branch is None or branch in DEFAULT_BRANCHES:
            shown = branch or "an unknown branch"
            return "deny", f"`git push` from {shown} could update the default branch. Push a named work branch."
    return "ask", "`git push` publishes commits to the remote. It needs explicit human authorization."


def check_gh_api(args: list[str]) -> Decision | None:
    method = None
    has_fields = False
    for index, word in enumerate(args):
        option, _, inline = word.partition("=")
        if option in {"-X", "--method"}:
            method = (inline or (args[index + 1] if index + 1 < len(args) else "")).upper()
        elif option.startswith("-X"):
            method = option[2:].upper()
        elif option in GH_API_FIELD_FLAGS or word.startswith(("-f", "-F")):
            has_fields = True
    text = " ".join(args)
    is_graphql = any(word.strip("/") == "graphql" for word in args if not word.startswith("-"))
    if is_graphql:
        mutating = re.search(r"\bmutation\b", text) is not None
    else:
        mutating = (method or ("POST" if has_fields else "GET")) != "GET"
    if not mutating:
        return None
    if any(label in text for label in GATE_LABELS):
        return "deny", label_reason()
    if is_graphql and "mergePullRequest" in text:
        return "deny", "Merging is a separate human gate. Merge the pull request yourself."
    if re.search(r"/pulls/\d+/merge\b", text):
        return "deny", "Merging is a separate human gate. Merge the pull request yourself."
    return "ask", "`gh api` with a mutating request changes GitHub state. It needs explicit human authorization."


def check_gh(args: list[str]) -> Decision | None:
    args = skip_options(args, GH_OPTIONS_WITH_VALUE)
    if not args:
        return None
    if args[0] == "api":
        return check_gh_api(args[1:])
    if len(args) < 2:
        return None
    actions = skip_options(args[1:], GH_OPTIONS_WITH_VALUE)
    if not actions:
        return None
    group, action = args[0], actions[0]
    if (group, action) in GH_DENY:
        return "deny", GH_DENY[(group, action)]
    if group in {"issue", "pr"} and action == "edit" and mentions_ready_label(args):
        return "deny", label_reason()
    if group == "label" and action == "delete" and mentions_ready_label(args):
        return "deny", "Gate labels are part of the workflow. Do not delete them."
    if action in GH_ASK.get(group, set()):
        return "ask", f"`gh {group} {action}` changes GitHub state. It needs explicit human authorization."
    return None


def granted_repository() -> str | None:
    """Return the repository of the publication grant that the planning runner gave this session."""
    kind, _, repository = os.environ.get(GRANT_VARIABLE, "").partition(":")
    return repository.lower() if kind == "publish" and re.fullmatch(r"[\w.-]+/[\w.-]+", repository) else None


def option_value(words: list[str], name: str) -> str | None:
    for index, word in enumerate(words):
        if word == name and index + 1 < len(words):
            return words[index + 1]
        if word.startswith(f"{name}="):
            return word.split("=", 1)[1]
    return None


def publication_granted(name: str, words: list[str], flag: str) -> bool:
    repository = granted_repository()
    if repository is None or flag != "--apply" or name not in PUBLISHER_SCRIPTS:
        return False
    if (option_value(words, "--repo") or "").lower() != repository:
        return False
    # Label definitions may name a gate label; applying one to an issue stays with the label-wave workflow.
    return name == "github_labels.py" or not mentions_ready_label(words)


def check_script(words: list[str]) -> Decision | None:
    options = (word.partition("=")[0] for word in words if word.startswith("--") and len(word) > 2)
    flag = next((opt for opt in options if any(full.startswith(opt) for full in GATED_FLAGS)), None)
    if flag is None:
        return None
    scripts = [word for word in words if word.lower().endswith(".py")]
    if not scripts:
        return None
    name = program_name(scripts[0])
    if publication_granted(name, words, flag):
        return "allow", f"`{name} --apply` is covered by the planning runner's publication grant."
    return "ask", f"`{name} {flag}` mutates GitHub state. It needs explicit human authorization."


def check_segment(words: list[str], depth: int) -> Decision | None:
    original = words
    words = strip_prefix(words)
    if not words:
        return None
    program = program_name(words[0])
    args = words[1:]
    if program.startswith(("-", "$")) or program in {"busybox", "uvx"}:
        return "ask", "This command wrapper requires human review."
    if program in {"eval", "source", ".", "env"}:
        return "deny", "Dynamic shell evaluation and env options are unavailable."
    if program == "uv" and args[:1] == ["run"] and len(args) > 1:
        if depth >= MAX_NESTING:
            return "deny", "Too many nested commands."
        nested = args[1:]
        while nested and nested[0].startswith("-"):
            option = nested[0]
            if option in {"--with", "--python"}:
                nested = nested[2:]
            elif option in {"--locked", "--frozen", "--no-sync", "--no-project", "--offline", "--quiet", "--"}:
                nested = nested[1:]
            else:
                break
        if nested and nested[0].startswith("-"):
            return "ask", "Unrecognized uv run options require human review."
        return check_segment(nested, depth + 1)
    if program == "git":
        for index, arg in enumerate(args):
            config = (
                args[index + 1] if arg == "-c" and index + 1 < len(args) else arg[2:] if arg.startswith("-c") else ""
            )
            if config.lstrip("=").casefold().startswith("alias."):
                return "deny", "Inline Git aliases are unavailable."
    interpreter = program in SHELL_WRAPPERS | {"dash", "ksh", "fish", "node", "ruby", "perl"} or re.fullmatch(
        r"(?:python|pypy)[0-9.]*", program
    )
    if interpreter:
        if program in {"node", "perl", "ruby"} and any(a.startswith(("-e", "-E", "--eval", "-p")) for a in args):
            return "deny", "Inline interpreter commands are unavailable."
        for arg in args:
            if arg in {"--", "-m"} or not arg.startswith("-"):
                break
            if re.fullmatch(r"-[a-zA-Z]*c.*", arg) or (program in {"pwsh", "powershell"} and arg.lower() == "-c"):
                return "deny", "Inline interpreter commands are unavailable."
    if program in SHELL_WRAPPERS and depth < MAX_NESTING:
        for index, word in enumerate(args[:-1]):
            if word.lower() in SHELL_COMMAND_FLAGS:
                return evaluate(args[index + 1], depth + 1)
    if program == "rtk" and depth < MAX_NESTING:
        return check_rtk(args, depth)
    if program == "git":
        return check_git(args)
    if program == "gh":
        return check_gh(args)
    decision = check_script(words)
    if decision and decision[0] == "allow" and original != words:
        return "ask", "Publication grants require an unwrapped command."
    return decision


def check_rtk(args: list[str], depth: int) -> Decision | None:
    """Judge the command that ``rtk`` runs, so the wrapper never hides a gated action.

    ``rtk git push`` runs ``git push``. The runner subcommands run argv, or one
    string through a shell: ``rtk run 'gh pr merge 1'``, ``rtk run -c …``,
    ``rtk run --command=…``, and ``rtk err --shell sh '…'``.
    """
    rest = skip_options(args, frozenset())
    if rest and rest[0] in RTK_RUNNERS:
        rest, shell, index = rest[1:], False, 0
        while index < len(rest) and rest[index].startswith("-"):
            option, equals, value = rest[index].partition("=")
            if option in RTK_COMMAND_FLAGS:
                text = value if equals else (rest[index + 1] if index + 1 < len(rest) else "")
                return evaluate(text, depth + 1)
            if option in RTK_OPTIONS_WITH_VALUE:
                shell = True
                index += 1 if equals else 2
                continue
            index += 1
        rest = rest[index:]
        if rest and (shell or len(rest) == 1):
            return evaluate(" ".join(rest), depth + 1)
    decision = check_segment(rest, depth + 1) if rest else None
    if decision is not None and decision[0] == "allow":
        # A grant covers one plain command only, never a wrapped one.
        return "ask", decision[1].replace("is covered by", "needs one plain command for")
    return decision


def fallback(command: str) -> Decision | None:
    """Judge a command that could not be tokenized, erring towards a decision."""
    if re.search(r"\bgh\s+pr\s+merge\b", command) or re.search(
        r"--(add|remove)-label\W+(" + "|".join(GATE_LABELS) + ")", command
    ):
        return "deny", "The command could not be parsed and contains a denied ELIMS action."
    if re.search(r"\b(git\s+push|gh\s+(pr|issue|label|release|project|api)\b)|--(apply|publish)\b", command):
        return "ask", "The command could not be parsed and may change remote state. Confirm it explicitly."
    return None


def evaluate(command: str, depth: int = 0) -> Decision | None:
    """Return the strictest decision for any simple command in ``command``."""
    if "$(" in command or "`" in command:
        return "deny", "Command substitution is unavailable."
    tokens = tokenize(command)
    if tokens is None:
        return fallback(command)
    result: Decision | None = None
    parts = list(segments(tokens))
    for words in parts:
        decision = check_segment(words, depth)
        if decision is None:
            continue
        if decision[0] == "deny":
            return decision
        if decision[0] == "allow" and (len(parts) > 1 or depth > 0):
            # A grant covers one plain command only, never a chain or a wrapped shell.
            decision = ("ask", decision[1].replace("is covered by", "needs one plain command for"))
        if result is None or result[0] == "allow":
            result = decision
    return result


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    command = payload.get("tool_input", {}).get("command")
    if not isinstance(command, str) or not command.strip():
        return 0
    decision = evaluate(command)
    if decision is None:
        return 0
    verdict, reason = decision
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": verdict,
            "permissionDecisionReason": f"ELIMS gate: {reason}",
        }
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
