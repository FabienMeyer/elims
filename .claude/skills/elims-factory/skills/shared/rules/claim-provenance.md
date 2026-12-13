# Claim provenance

Distinguish repository evidence from agent inference in architecture, impact
maps, reviews, and technical documentation.

- `[EXTRACTED]`: directly supported by a cited file, symbol, command result,
  schema, configuration value, or approved artifact.
- `[INFERRED]`: derived from named extracted premises. State the reasoning and
  the check that could disprove it.
- `[UNVERIFIED]`: evidence is unavailable. Follow `assumption-lifecycle.md`.

An inference is not an accepted fact merely because it is plausible. Decisions
may use an inference when its uncertainty and consequence are explicit, but a
gate-critical claim must be verified or accepted as risk by a human.

For broad cross-cutting changes, trace callers, imports, configuration,
schemas, documentation, and runtime boundaries. A deterministic code graph may
accelerate discovery when one is already available, but it is optional. Treat
graph edges as extracted or inferred according to their provenance and verify
material inferred edges in source before using them as gate evidence.
