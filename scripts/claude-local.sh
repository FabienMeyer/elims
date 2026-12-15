#!/usr/bin/env bash
# Start Claude Code on a local Ollama model for small chores.
# Usage: scripts/claude-local.sh [model] [claude arguments...]
# See docs/operations/local-models.md.
set -euo pipefail

model="${ELIMS_LOCAL_MODEL:-qwen3-coder}"
if [[ $# -gt 0 && "$1" != -* ]]; then
  model="$1"
  shift
fi
host="${OLLAMA_HOST:-http://localhost:11434}"
[[ "$host" == http* ]] || host="http://$host"

if ! curl -fsS "$host/api/tags" >/dev/null 2>&1; then
  echo "Ollama does not answer on $host. Start it with 'ollama serve'." >&2
  exit 1
fi

export ANTHROPIC_BASE_URL="$host"
export ANTHROPIC_AUTH_TOKEN="ollama"
export ANTHROPIC_API_KEY=""
export ANTHROPIC_MODEL="$model"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="$model"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$model"
export ANTHROPIC_DEFAULT_OPUS_MODEL="$model"
export CLAUDE_CODE_SUBAGENT_MODEL="$model"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1

exec claude --model "$model" "$@"
