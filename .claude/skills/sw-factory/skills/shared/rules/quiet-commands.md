# Quiet commands

Every command output stays in the session context, and each later turn reads
it again. Keep command output short so that a chapter spends its tokens on the
work, not on old logs.

1. Run the focused check first: the test file, test node, or package that the
   change touches. Run the full suite once, before the verdict or the handoff.
2. Use the quiet options. For pytest, use `-q --tb=short`. For Vitest, use
   `--reporter=dot`. For Playwright, use `--reporter=line`. For ruff and mypy, the default output is
   already short.
3. Cut long output. Pipe a build, install, or server log through `tail -n 60`
   (PowerShell: `Select-Object -Last 60`). Show more only when the tail does not
   contain the failure.
4. Do not rerun a check that passed when no file or installed dependency
   changed since that run. Cite the earlier result.
5. After a failure, rerun only the failed tests while you fix them (pytest
   `--lf`, Vitest with the test file, Playwright `--last-failed`). Run the full
   set again before the verdict.
6. Do not print whole files to read them. Read the lines that matter.

This rule does not reduce evidence. Record the exact command and its result in
the report, and keep the full log in the run artifacts when a gate needs it.
