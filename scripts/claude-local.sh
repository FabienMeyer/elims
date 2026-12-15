#!/usr/bin/env bash
# Start Claude Code on a local Ollama model for small chores.
# Usage: scripts/claude-local.sh [--local-only] [model] [claude arguments...]
# See docs/operations/local-models.md.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
local_only="${ELIMS_LOCAL_ONLY:-0}"
if [[ "${1:-}" == "--local-only" ]]; then
  local_only=1
  shift
fi
model="${ELIMS_LOCAL_MODEL:-qwen3-coder}"
if [[ $# -gt 0 && "$1" != -* ]]; then
  model="$1"
  shift
fi
host="${OLLAMA_HOST:-http://localhost:11434}"
[[ "$host" == http* ]] || host="http://$host"
min_context="${ELIMS_LOCAL_MIN_CONTEXT:-65536}"

preflight=(preflight --host "$host" --model "$model" --min-context "$min_context"
  --timeout "${ELIMS_LOCAL_PREFLIGHT_TIMEOUT:-5}")
[[ "$local_only" == 1 ]] && preflight+=(--local-only)
# The preflight stops here when Ollama, the model, or its context window is not usable.
# Nothing below runs without it, so the session never starts against Claude by mistake.
read -r -a python <<<"${ELIMS_PYTHON:-uv run --no-project --quiet python}"
"${python[@]}" "$root/.claude/skills/sw-factory/skills/shared/scripts/local_model.py" "${preflight[@]}"

# Point every model alias, subagent, and background call at the local model, for this process only.
unset ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CODE_USE_BEDROCK CLAUDE_CODE_USE_VERTEX \
  CLAUDE_CODE_USE_FOUNDRY ANTHROPIC_SMALL_FAST_MODEL
export ANTHROPIC_BASE_URL="$host"
export ANTHROPIC_AUTH_TOKEN="ollama"
export ANTHROPIC_MODEL="$model"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="$model"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$model"
export ANTHROPIC_DEFAULT_OPUS_MODEL="$model"
export ANTHROPIC_DEFAULT_FABLE_MODEL="$model"
export CLAUDE_CODE_SUBAGENT_MODEL="$model"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
# Local models answer slowly; a request that takes longer than this fails instead of hanging.
export API_TIMEOUT_MS="${ELIMS_LOCAL_API_TIMEOUT_MS:-600000}"
export ELIMS_LOCAL_SESSION=1

args=()
if [[ "$local_only" == 1 ]]; then
  # No cloud inference, no MCP server, and no web tools. Bash can still reach the network.
  # The tool list comes first because --disallowedTools takes every value up to the next option.
  args+=(--disallowedTools WebFetch WebSearch --strict-mcp-config)
fi
args+=(--model "$model" --settings "$root/.claude/local-session.settings.json")

exec "${ELIMS_CLAUDE:-claude}" "${args[@]}" "$@"
