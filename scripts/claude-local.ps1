# Start Claude Code on a local Ollama model for small chores.
# Usage: ./scripts/claude-local.ps1 [-Model <name>] [-LocalOnly] [-- claude arguments...]
# See docs/operations/local-models.md.
[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$Model = $(if ($env:ELIMS_LOCAL_MODEL) { $env:ELIMS_LOCAL_MODEL } else { "qwen3-coder" }),
    [switch]$LocalOnly,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ClaudeArgs
)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
if ($env:ELIMS_LOCAL_ONLY -eq "1") { $LocalOnly = $true }
$OllamaHost = if ($env:OLLAMA_HOST) { $env:OLLAMA_HOST } else { "http://localhost:11434" }
if ($OllamaHost -notmatch "^https?://") { $OllamaHost = "http://$OllamaHost" }
$MinContext = if ($env:ELIMS_LOCAL_MIN_CONTEXT) { $env:ELIMS_LOCAL_MIN_CONTEXT } else { "65536" }
$Timeout = if ($env:ELIMS_LOCAL_PREFLIGHT_TIMEOUT) { $env:ELIMS_LOCAL_PREFLIGHT_TIMEOUT } else { "5" }

# The preflight stops here when Ollama, the model, or its context window is not usable.
# Nothing below runs without it, so the session never starts against Claude by mistake.
$Python = @(if ($env:ELIMS_PYTHON) { $env:ELIMS_PYTHON -split " " } else { "uv", "run", "--no-project", "--quiet", "python" })
$Preflight = @(
    (Join-Path $Root ".claude/skills/sw-factory/skills/shared/scripts/local_model.py"),
    "preflight", "--host", $OllamaHost, "--model", $Model, "--min-context", $MinContext, "--timeout", $Timeout
)
if ($LocalOnly) { $Preflight += "--local-only" }
$PythonArgs = @()
if ($Python.Count -gt 1) { $PythonArgs = $Python[1..($Python.Count - 1)] }
& $Python[0] @PythonArgs @Preflight
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Point every model alias, subagent, and background call at the local model, for this process only.
foreach ($Name in "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY", "ANTHROPIC_SMALL_FAST_MODEL") {
    Remove-Item "Env:$Name" -ErrorAction SilentlyContinue
}
$env:ANTHROPIC_BASE_URL = $OllamaHost
$env:ANTHROPIC_AUTH_TOKEN = "ollama"
$env:ANTHROPIC_MODEL = $Model
$env:ANTHROPIC_DEFAULT_HAIKU_MODEL = $Model
$env:ANTHROPIC_DEFAULT_SONNET_MODEL = $Model
$env:ANTHROPIC_DEFAULT_OPUS_MODEL = $Model
$env:ANTHROPIC_DEFAULT_FABLE_MODEL = $Model
$env:CLAUDE_CODE_SUBAGENT_MODEL = $Model
$env:CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC = "1"
# Local models answer slowly; a request that takes longer than this fails instead of hanging.
$env:API_TIMEOUT_MS = if ($env:ELIMS_LOCAL_API_TIMEOUT_MS) { $env:ELIMS_LOCAL_API_TIMEOUT_MS } else { "600000" }
$env:ELIMS_LOCAL_SESSION = "1"

$Arguments = @()
if ($LocalOnly) {
    # No cloud inference, no MCP server, and no web tools. Bash can still reach the network.
    # The tool list comes first because --disallowedTools takes every value up to the next option.
    $Arguments += @("--disallowedTools", "WebFetch", "WebSearch", "--strict-mcp-config")
}
$Arguments += @("--model", $Model, "--settings", (Join-Path $Root ".claude/local-session.settings.json"))
if ($ClaudeArgs.Count -gt 0 -and $ClaudeArgs[0] -eq "--") { $ClaudeArgs = $ClaudeArgs | Select-Object -Skip 1 }
if ($ClaudeArgs) { $Arguments += $ClaudeArgs }

$Claude = if ($env:ELIMS_CLAUDE) { $env:ELIMS_CLAUDE } else { (Get-Command claude -ErrorAction SilentlyContinue).Source }
if (-not $Claude) { $Claude = Join-Path $env:USERPROFILE ".local\bin\claude.exe" }
& $Claude @Arguments
exit $LASTEXITCODE
