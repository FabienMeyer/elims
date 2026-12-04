# Workflow policy

`.claude/skills/shared/workflow_policy.py` is the canonical, versioned source
for chapter names, Project statuses, protected labels, branch mappings, risk,
workflow profiles, minimum evidence contracts, and unattended delivery routing.

Skills decide whether their specialist evidence passes. They must not redefine
workflow transitions or risk exceptions. The owning script validates and
applies each transition:

- `flow.py` owns approvals, dependency waves, and acceptance handoff;
- `afk_delivery.py` owns unattended Chapter 5–8 routing;
- `run_manifest.py` owns append-only recovery checkpoints and mutation
  idempotency records;
- `assess_verification.py` owns Chapter 6 receipt validation, confidence, and
  escalation classification;
- `assess_documentation.py` owns Chapter 7 impact inference, freshness, scope,
  and independent-review receipt validation;
- `merge_readiness.py` owns exact-commit acceptance validation and the final
  evidence-backed merge-readiness decision;
- `assess_security.py` owns passive scanner selection, evidence normalization,
  database freshness, and exception-expiry validation;
- `guard_gated_mutations.py` is a command-text backstop, not a security sandbox;
- GitHub workflows revalidate actor, issue, pull request, status, and commit.

Policy changes must fail closed for missing or unknown risk labels. Never infer
human approval, acceptance, production authorization, or destructive intent.

Chapter 6 confidence is categorical rather than a percentage. Complete,
independent, same-anchor evidence is `high/pass`. Justified not-applicable
evidence or a declared limitation is `medium/escalate` and requires an explicit
human decision. Missing, failed, skipped, malformed, non-independent, or
wrong-anchor evidence is `low/block`. An agent cannot waive either outcome.

A `risk:low` label permits an acceptance waiver only when the approved profile
and factors also make human acceptance unnecessary. Security, privacy,
authorization, migration, production, infrastructure, destructive data,
hardware, significant, and critical changes retain the human gate. Acceptance
must be a structured human-supplied receipt bound to the issue and exact head.

Workflow profiles are `trivial`, `standard`, `significant`, and `critical`.
Agents may escalate a profile. They must not lower a computed profile without
the recorded human exception introduced by Chapter 1. Until profile assessment
is implemented, a missing or unknown profile resolves to `critical`.
