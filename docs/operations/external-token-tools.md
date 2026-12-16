# External token tools (optional)

Two third-party tools can make the factory's Claude Code sessions read less
tool output: **RTK** compacts the output of shell commands, and **Context Mode**
indexes a large file so that a session searches it instead of reading all of
it. Both are off by default. The factory, its gates, and the CI work the same
when neither is installed.

Turn one on only to measure it with the benchmark below. Do not turn either on
by default until the benchmark shows a lower cost per accepted leaf with the
same verification results.

## Summary

| | RTK | Context Mode |
| --- | --- | --- |
| Reviewed version | `rtk-oss` 1.3.0 (tag `v1.3.0`, commit `b3693b49`) | `context-mode` 2.2.20 (npm, commit `f9dbfa14`) |
| Licence | Apache-2.0 (`rtk-oss`); the default `rtk` edition adds BUSL-1.1 code | Elastic License 2.0 (source-available, not OSI) |
| Switch | `ELIMS_RTK=1` | `ELIMS_CONTEXT_MODE=1` |
| Where it runs | Every session that loads the `sw-factory` plugin, for 12 read-only command forms | Chapter 6 runner sessions only, MCP server only, no hooks |
| Verdict | Integrated, narrow, off by default | Integrated as an experiment, restricted, off by default |
| Savings in ELIMS | Not verified end to end | Not verified end to end |

## Security and dependency assessment

### RTK

- **Source and release.** [rtk-ai/rtk](https://github.com/rtk-ai/rtk), a Rust
  CLI. Release `v1.3.0` (2026-11-30). Development is very active (about 1,400
  commits since September 2026, daily `dev-*` pre-releases). Release archives
  carry a `checksums.txt`; `external_tools.py` records the SHA-256 of each
  `rtk-oss` archive.
- **Licence.** The default `rtk` binary links the `rtk-engine` crate under
  BUSL-1.1 (production use allowed by an Additional Use Grant, change to
  Apache-2.0 on 2030-09-09). Use the **`rtk-oss`** archive: Apache-2.0 only and
  compatible with the ELIMS MIT licence. ELIMS does not vendor or redistribute
  RTK.
- **Known vulnerabilities.** CVE-2026-45792 (project-local `.rtk/filters.toml`
  could silently rewrite output; fixed in 0.32.0 by a trust step) and
  CVE-2026-54555 (the permission splitter missed shell constructs, so the
  upstream hook auto-allowed hidden commands; fixed in 0.42.2). Both are fixed
  in 1.3.0. The ELIMS hook also refuses to run when `.rtk/` exists or
  `RTK_TRUST_PROJECT_FILTERS` is set.
- **Telemetry and network.** The usage ping needs a compiled-in endpoint, an
  explicit `rtk telemetry enable` consent, and no `RTK_TELEMETRY_DISABLED=1`.
  It sends counters, not command content. ELIMS sets
  `RTK_TELEMETRY_DISABLED=1`. Other network features (classifiers, remote
  pipelines, `rtk-proxy`, `rtk llm-proxy`) are opt-in through configuration and
  ELIMS uses none of them. Never use `rtk-proxy` or `rtk claude`: they route
  model traffic through a local proxy.
- **Repository content and credentials.** RTK runs the command locally and
  stores tracking counters and failed-command output in local SQLite files.
  ELIMS points them at `.elims-cache/rtk/` (git-ignored).
- **Upstream hook not used.** `rtk init -g` writes a global hook into
  `~/.claude/settings.json` that returns `permissionDecision: "allow"` for
  rewritten commands. ELIMS does not use it. Its own hook
  (`rtk_rewrite.py`) returns only `updatedInput`, so the permission rules, the
  gate guard, and auto mode decide as before.

### Context Mode

- **Source and release.** [mksglu/context-mode](https://github.com/mksglu/context-mode),
  TypeScript, published to npm as a bundled build (`server.mjs`, 2.2 MB) with no
  runtime dependencies and no install scripts. Release 2.2.20 (2026-12-13).
  Development is very fast (about 2,900 commits since September 2026, many
  patch releases a week), so each pin is a snapshot. npm integrity:
  `sha512-ENI9S0sS…087zg==` (full value in `external_tools.py`). Requires
  Node.js 24.15 or later.
- **Licence.** Elastic License 2.0. Internal use as a developer tool is
  permitted; offering it as a hosted service is not. It is not an open-source
  licence, so ELIMS does not vendor it.
- **Known vulnerabilities.** CVE-2026-147799 (before 2.0.0, the deny policy of
  `ctx_execute` was skipped when `CLAUDE_PROJECT_DIR` was unset). ELIMS removes
  `ctx_execute` from the session and denies it in the guard.
- **What it does by default.** The Claude Code plugin installs hooks on
  `PreToolUse` (denies large `Read`, `Bash`, and `WebFetch` calls and redirects
  them to `ctx_execute`), `PostToolUse` on every MCP tool, `SessionStart`, and
  `UserPromptSubmit`. `ctx_execute` and `ctx_batch` run arbitrary code on the
  host. MCP tools bypass the shell gate guard, so this would let a session run
  commands that `guard_gated_mutations.py` denies. ELIMS does **not** install
  the plugin or its hooks.
- **Telemetry and network.** No telemetry. Network calls: URL fetch for
  `ctx_index` (denied in ELIMS), version checks in `ctx_doctor` (denied), and
  `npm` or `gh` in `ctx_upgrade` (denied). `npx` downloads the pinned package
  from `registry.npmjs.org` once. `npx` pins the version but does not check the
  recorded integrity value; check it yourself with
  `npm view context-mode@2.2.20 dist.integrity` before the first run.
- **Storage.** One SQLite FTS5 database per project under
  `CONTEXT_MODE_DATA_DIR`. ELIMS sets it to `.elims-cache/context-mode/ch06/`
  (git-ignored). Indexed text is a copy of repository files and stays on the
  machine.

## RTK integration

`.claude/skills/sw-factory/hooks/hooks.json` registers `rtk_rewrite.py` on
`PreToolUse` for `Bash`. When `ELIMS_RTK` is unset the hook exits in the shell
before Python starts. When it is on, a command is rewritten only if all of
these hold:

1. It is one simple command: no pipe, redirect, chain, subshell, expansion,
   glob, or leading variable assignment.
2. Its program and first words are on the reviewed list, alone or after a bare
   `uv run`:
   `git status`, `git log`, `git branch`, `gh pr list`, `gh pr checks`,
   `gh issue list`, `gh run list`, `ruff check`, `ruff format`, `mypy`,
   `docker ps`, `docker compose ps`.
3. No `.rtk/` folder exists and `RTK_TRUST_PROJECT_FILTERS` is unset.
4. `rtk --version` reports exactly 1.3.0.
5. `rtk rewrite` proposes the same words with one `rtk` inserted before the
   program. Any other change keeps the original.

Then `git status` becomes `rtk git status` and `uv run ruff check backend`
becomes `uv run rtk ruff check backend`. RTK runs the same program with the same
arguments and returns its exit code. `rtk git log` shows at most 10 commits (50
with `--oneline`) and shortens long commit bodies with a `[+N lines omitted]`
notice; run `ELIMS_RTK=0 git log …` when the full history matters.

These stay raw, with the reason checked against 1.3.0:

| Command | Reason |
| --- | --- |
| `pytest` | RTK drops the pytest warnings summary when all tests pass (measured below) |
| `vitest` | RTK rewrites `vitest run` to `rtk vitest` and drops `run` |
| `npm run …` | RTK rewrites `npm run lint` to `rtk lint`, a different program |
| `npx …`, Playwright | RTK routes them to its own filters; not checked on ELIMS reports |
| `git diff`, `git show` | Reviewers need the complete diff |
| `gh pr view`, `gh issue view` | Bodies hold specifications and evidence |
| `gh run view --log`, `docker compose logs` | Logs are evidence; deduplication can hide the first error |

**Bypass.** Put any variable assignment first, for example
`ELIMS_RTK=0 git status`, or add a pipe. **Evidence.** The quiet-commands rule
still applies: save a log that a gate needs to a file, which RTK never touches.
For a failed command, RTK prints `[full output: rtk recall <hash>]`; run that
command to read the complete output.

The gate guard reads through RTK: `rtk git push`, `uv run rtk git push`,
`rtk run …`, `rtk proxy …`, `rtk err …`, a single shell string
(`rtk run 'gh pr merge 1'`), `-c`, `--command=…`, and `--shell` forms get the
same decision as the command without RTK.

### Turn RTK on

1. Download the `rtk-oss` archive for your platform from the
   [v1.3.0 release](https://github.com/rtk-ai/rtk/releases/tag/v1.3.0) and the
   `checksums.txt` file. Check the hash against `checksums.txt` and against
   `RTK_SHA256` in `external_tools.py`. Do not run `install.sh` or
   `rtk init`.

   ```bash
   sha256sum rtk-oss-x86_64-unknown-linux-musl.tar.gz
   tar -xzf rtk-oss-x86_64-unknown-linux-musl.tar.gz -C ~/.local/bin rtk
   ```

   ```powershell
   (Get-FileHash rtk-oss-x86_64-pc-windows-msvc.zip -Algorithm SHA256).Hash
   Expand-Archive rtk-oss-x86_64-pc-windows-msvc.zip -DestinationPath C:\Tools\rtk
   ```

2. Put `rtk` on `PATH`, or set `ELIMS_RTK_BIN` to its full path.
3. Print the settings block and copy it into `.claude/settings.local.json`
   (git-ignored, yours only):

   ```bash
   uv run python .claude/skills/sw-factory/skills/shared/external_tools.py settings
   ```

   For an AFK run, set `ELIMS_RTK=1` in the shell that starts
   `afk_delivery.py`; the runner adds the data and telemetry variables.
4. Check: `uv run python .claude/skills/sw-factory/skills/shared/external_tools.py status`
   and `… external_tools.py check --command "git status"`.

On Windows, Claude Code runs Bash commands in Git Bash, so the hook works the
same. PowerShell tool calls are never rewritten.

## Context Mode integration

With `ELIMS_CONTEXT_MODE=1`, `afk_delivery.py` adds the pinned server to the
**Chapter 6** session only. It writes
`artifacts/afk-delivery/<issue>/ch06-context-mode.mcp.json`, keeps
`--strict-mcp-config`, and removes `ctx_execute`, `ctx_batch`, `ctx_doctor`,
`ctx_upgrade`, and `ctx_purge` with `--disallowedTools`. `guard_mcp.py` denies
them too, under any server name, and also denies `ctx_index` on a URL, on a
folder, or on secret paths (`.env*`, `secrets/`, `.git/`,
`settings.local.json`, `*.pem`, `*.key`, `*.p12`, `*.pfx`). The session keeps `ctx_index` (one
local file or text), `ctx_search`, `ctx_resume`, and `ctx_stats`.

Context Mode never replaces evidence. The indexed file stays where it is, the
search returns excerpts with their source, and verifiers cite the file and the
command that made it. A verifier reads the original lines before it states a
finding.

Requirements: Node.js 24.15 or later and `npx` on `PATH`. If the server cannot
start, Claude Code continues without it and the verifier reads files as usual.

For an interactive verification session, write the same configuration and
start Claude Code with the arguments it prints:

```bash
uv run python .claude/skills/sw-factory/skills/shared/external_tools.py mcp-config
claude --mcp-config .elims-cache/context-mode/ch06-context-mode.mcp.json \
  --disallowedTools "mcp__context-mode__ctx_batch,mcp__context-mode__ctx_doctor,mcp__context-mode__ctx_execute,mcp__context-mode__ctx_purge,mcp__context-mode__ctx_upgrade"
```

Do not install the Context Mode plugin from a marketplace for this repository.

### Data, retention, and cleanup

| Tool | Location | Content | Retention |
| --- | --- | --- | --- |
| RTK | `.elims-cache/rtk/` | Command counters, output of failed commands | Until cleaned |
| Context Mode | `.elims-cache/context-mode/ch06/` | Full-text index of the files a verifier indexed | Until cleaned |

Delete both with
`uv run python .claude/skills/sw-factory/skills/shared/external_tools.py clean`.
Delete the folder before you share a machine or an archive of the checkout.

## Benchmark

`external_tools_bench.py` has three parts.

- `outputs` runs `.claude/evals/external-tools/scenarios.json` with no model.
  It reports raw and compact size, both exit codes, and whether every evidence
  marker is still visible. It exits non-zero when an exit code or a marker is
  lost.
- `plan` prints the end-to-end protocol: the same leaf, revision, model, and
  Claude Code version in four configurations (baseline, RTK only, Context Mode
  only, both), repeated.
- `sessions` reads the `metrics.md` and `chNN.jsonl` files of those runs and
  reports uncached input, cache creation, cache read, and output tokens, cost,
  median duration, tool calls, correction rounds, first-pass acceptance, and the
  **cost per accepted leaf**.

```bash
uv run python .claude/skills/sw-factory/skills/shared/scripts/external_tools_bench.py outputs --out artifacts/external-tools-bench/outputs
uv run python .claude/skills/sw-factory/skills/shared/scripts/external_tools_bench.py plan --issue 41 --revision <sha> --repeats 3
uv run python .claude/skills/sw-factory/skills/shared/scripts/external_tools_bench.py sessions artifacts/external-tools-bench
```

### Output results (2026-12-15, Linux, RTK 1.3.0, Context Mode 2.2.20)

Command output only, on this repository at `1a682db`. Token counts are not
model counts. Rows marked *probe* run RTK on an excluded command to show why
it is excluded.

| Scenario | Raw bytes | Compact bytes | Saved | Exit code kept | Evidence kept |
| --- | ---: | ---: | ---: | --- | --- |
| `git status` | 914 | 527 | 42% | yes | yes |
| `git log -20` | 12,714 | 5,785 | 55% | yes | yes (long commit bodies cut) |
| `uv run ruff check …` (7 findings) | 4,228 | 1,012 | 76% | yes | yes |
| `uv run ruff format --check …` | 2,307 | 2,307 | 0% | yes | yes |
| `uv run mypy backend/app` | 180 | 158 | 12% | yes | yes |
| `gh run list --limit 20` | 3,151 | 669 | 79% | yes | yes |
| *probe* `git diff HEAD~3` | 219,675 | 36,144 | 84% | yes | not checked |
| *probe* pytest, early failure | 1,527 | 383 | 75% | yes | **no**: mid-run warning lost |
| *probe* pytest, pass with warning | 605 | 162 | 73% | yes | **no**: warning lost |
| Context Mode, 829 KB log, one error | 828,927 | 927 | 99.9% | n/a | yes |

What this shows:

- RTK keeps exit codes in every case. On the reviewed commands it keeps every
  finding. Its pytest filter loses warnings, so pytest stays raw.
- The reviewed commands already print little in ELIMS. The factory's
  quiet-commands rule (`-q`, `tail -n 60`) gets most of the same effect, so the
  saving per session is expected to be small.
- Context Mode finds one error in a large log with about 1 KB of output, but
  `grep -n ERROR` finds it with about 80 bytes. Its value depends on files where
  the verifier does not know what to search for.

**End-to-end savings are unverified.** This environment cannot run real model
sessions for the four configurations. Run `plan`, then `sessions`, before
changing any default.

## Rollback

- **Turn off:** unset `ELIMS_RTK` and `ELIMS_CONTEXT_MODE`, or remove them from
  `.claude/settings.local.json`. The next tool call runs raw.
- **Clean data:** `external_tools.py clean`.
- **Uninstall:** delete the `rtk` binary. Context Mode leaves nothing outside
  the npm cache and `.elims-cache/`.
- **Remove the integration:** revert the commit. The changes are additive:
  `external_tools.py`, `rtk_rewrite.py` and its `hooks.json` entry, the RTK and
  Context Mode branches in the two guards, three lines in `afk_delivery.py`,
  the benchmark, its scenarios, and this page.
