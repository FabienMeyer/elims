# Start Claude Code on a local Ollama model for small chores.
# Usage: ./scripts/claude-local.ps1 [-Model <name>] [claude arguments...]
# See docs/operations/local-models.md.
param(
    [string]$Model = $(if ($env:ELIMS_LOCAL_MODEL) { $env:ELIMS_LOCAL_MODEL } else { "qwen3-coder" }),
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ClaudeArgs
)
$ErrorActionPreference = "Stop"

$OllamaHost = if ($env:OLLAMA_HOST) { $env:OLLAMA_HOST } else { "http://localhost:11434" }
if ($OllamaHost -notmatch "^https?://") { $OllamaHost = "http://$OllamaHost" }

try {
    Invoke-RestMethod -Uri "$OllamaHost/api/tags" -TimeoutSec 5 | Out-Null
} catch {
    Write-Error "Ollama does not answer on $OllamaHost. Start it with 'ollama serve'."
    exit 1
}

# Set the variables for this process only, so the normal claude command keeps using Claude.
$env:ANTHROPIC_BASE_URL = $OllamaHost
$env:ANTHROPIC_AUTH_TOKEN = "ollama"
$env:ANTHROPIC_API_KEY = ""
$env:ANTHROPIC_MODEL = $Model
$env:ANTHROPIC_DEFAULT_HAIKU_MODEL = $Model
$env:ANTHROPIC_DEFAULT_SONNET_MODEL = $Model
$env:ANTHROPIC_DEFAULT_OPUS_MODEL = $Model
$env:CLAUDE_CODE_SUBAGENT_MODEL = $Model
$env:CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC = "1"

$Claude = (Get-Command claude -ErrorAction SilentlyContinue).Source
if (-not $Claude) { $Claude = Join-Path $env:USERPROFILE ".local\bin\claude.exe" }
& $Claude --model $Model @ClaudeArgs
exit $LASTEXITCODE
