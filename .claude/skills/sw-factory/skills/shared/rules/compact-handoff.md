# Compact handoff

A forked skill's final response goes back into the orchestrator's context, and
every later turn of the chapter reads it again. Keep the handoff complete but
short.

1. Give the verdict first, then the items that the next step must act on:
   required findings, blocked gates, and failed checks, each in full with its
   evidence (file, line, command, and the relevant output lines).
2. Give each passed check one line: the command or criterion and its result.
3. Do not copy artifact text, diffs, whole logs, or file contents. Cite the
   path, section, or line range instead.
4. Do not narrate the steps you took. Report results.
5. When the skill writes an evidence file, a test, or a report artifact, give
   its path and do not repeat its content.
6. Copy the `elims-follow-up` and `elims-observation` blocks in full. The
   runner parses them.

Every section that the skill's report format requires stays in the report. A
section with nothing to report gets one line, for example `None.`
