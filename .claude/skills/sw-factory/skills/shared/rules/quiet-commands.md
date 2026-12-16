# Quiet commands

Every command output stays in the session context, and each later turn reads
it again. Keep command output short so that a chapter spends its tokens on the
work, not on old logs.

1. Run checks through the check runner. It keeps the complete output in
   `artifacts/checks/` as evidence, preserves the exit code, and prints a short
   JSON result with the test counts and the extracted failure lines:

   ```bash
   uv run python .claude/skills/sw-factory/skills/shared/scripts/run_check.py \
       --name backend-tests -- uv run pytest -q --tb=short backend/tests
   ```

   Read the log that the result names only when the extracted lines do not
   explain the failure. Cite the command, the exit code, and the log path as
   evidence.
2. Run the focused check first: the test file, test node, or package that the
   change touches. Run the full suite once, before the verdict or the handoff.
3. Use the quiet options. For pytest, use `-q --tb=short`. For Vitest, use
   `--reporter=dot`. For Playwright, use `--reporter=line`.
4. Add `--reuse --inputs <paths>` only to repeat a passing check whose inputs
   you did not change, outside verification. The runner reuses a passing result
   only when the command, the input file contents, the lockfiles, and the
   runtime are identical. Chapter 6 and 8 sessions get `ELIMS_CHECK_REUSE=off`
   and always run the check again. Never use reuse for evidence of a gate.
5. After a failure, rerun only the failed tests while you fix them (pytest
   `--lf`, Vitest with the test file, Playwright `--last-failed`). Run the full
   set again before the verdict.
6. Do not print whole files to read them. Read the lines that matter.

This rule does not reduce evidence: the complete log stays on disk with
secrets redacted.
