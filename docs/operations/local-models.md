# Local models with Ollama

Claude Code can run on a local model through Ollama, which serves the Anthropic
Messages API on `http://localhost:11434`. Use it for small interactive chores on
your own machine, such as explaining a file, drafting a commit message, renaming
symbols, or summarizing a log. It costs no plan usage and sends no code to a
hosted service.

## Scope

A Claude Code session talks to one backend. When a session runs on Ollama, every
skill and subagent in it runs on the local model, whatever model its `SKILL.md`
frontmatter names. For that reason:

- The factory, its delivery skills, the AFK runners, and the GitHub workflows
  keep using Claude. Do not start `/idea-shaper`, a delivery chapter, or a review
  skill in a local session.
- Treat local output as a draft. The normal reviews and checks still decide
  whether a change is ready.
- The gate and MCP guard hooks in `.claude/settings.json` still apply.
- The launcher adds `.claude/local-session.settings.json`. Its hook blocks
  every factory skill and command (a typed `/name` or a `Skill` tool call) in
  the local session.

## Setup

1. Install Ollama 0.14 or later from [ollama.com](https://ollama.com/download).
2. Pull a coding model that supports tool calls and fits in your GPU memory, for
   example `ollama pull qwen3-coder` or `ollama pull gpt-oss:20b`.
   On a 12 GB GPU with 64 GB of system RAM, both fit with part of the model in
   system RAM. They are mixture-of-experts models with few active parameters, so
   the offload stays usable; expect slower answers than Claude.
3. Give it a context window of at least 64k tokens. Claude Code sends a large
   system prompt, and a smaller window truncates it. Set
   `OLLAMA_CONTEXT_LENGTH=65536` before `ollama serve`, or set the Ollama app's
   context slider.

## Start a local session

Run the launcher from the repository root. Before Claude Code starts, its
preflight (`local_model.py preflight`) checks within 5 seconds that Ollama
answers, that the model is pulled, and that the model's context window is at
least 64k tokens (`ELIMS_LOCAL_MIN_CONTEXT`). When Ollama does not expose the
configured window, it warns. A failed preflight stops the launcher: Claude Code
never starts, so a session cannot fall back to Claude. The launcher then points
Claude Code at Ollama for this process only, removes Claude credentials from
its environment, maps every model alias and subagent to the local model, and
sets a request timeout of 10 minutes (`ELIMS_LOCAL_API_TIMEOUT_MS`).

```powershell
./scripts/claude-local.ps1                      # default model qwen3-coder
./scripts/claude-local.ps1 -Model gpt-oss:20b   # another model
```

```bash
scripts/claude-local.sh                 # default model qwen3-coder
scripts/claude-local.sh gpt-oss:20b     # another model
```

Extra arguments go to `claude`, for example
`scripts/claude-local.sh qwen3-coder -p "explain backend/app/main.py"`. In
PowerShell, put them after `--`:
`./scripts/claude-local.ps1 -Model qwen3-coder -- -p "explain backend/app/main.py"`.
Set `ELIMS_LOCAL_MODEL` to change the default model and `OLLAMA_HOST` to reach
Ollama on another address. Your normal `claude` command keeps using Claude.

## Local-only mode

Add `--local-only` (Bash) or `-LocalOnly` (PowerShell), or set
`ELIMS_LOCAL_ONLY=1`, when no prompt may reach a hosted model:

```bash
scripts/claude-local.sh --local-only qwen3-coder
```

```powershell
./scripts/claude-local.ps1 -LocalOnly -Model qwen3-coder
```

The preflight then requires a loopback Ollama host (`localhost`, `127.0.0.1`,
or `::1`), and the session starts with no MCP server (`--strict-mcp-config`)
and without the `WebFetch` and `WebSearch` tools.

Local-only mode stops cloud inference and the tools that reach remote services
on their own. It does not isolate the machine: commands that the session runs
through `Bash`, such as `git push`, `curl`, or a package install, can still use
the network, and the gate guard still asks before risky ones. When code must
not leave the machine at all, block outbound traffic for the session with the
operating system firewall.

## Simple tasks without Claude Code

For single-shot tasks such as summarizing a check log or classifying a test
failure, `delegate.py` calls the Ollama chat API directly and validates the
answer. See [Factory optimization](factory-optimization.md#model-delegation).
