# Workflow policy

`.claude/skills/elims-factory/skills/shared/workflow_policy.py` is the canonical, versioned source
for chapter names, Project statuses, protected labels, branch mappings, risk,
workflow profiles, minimum evidence contracts, and unattended delivery routing.

Skills decide whether their specialist evidence passes. They must not redefine
workflow transitions or risk exceptions. The owning script validates and
applies each transition:

- `flow.py` owns approvals (human approvals and the policy approval of a
  reviewed issue plan), dependency waves within the parallel limit, transient
  retries, acceptance handoff, and the human decision on Chapter 6 limitations;
- `afk_planning.py` owns unattended Chapter 3–4 routing after the human
  definition approval;
- `afk_delivery.py` owns unattended Chapter 5–8 routing for one leaf;
- `afk_feature.py` owns the feature pull request and the single Chapter 8 of a
  feature-mode plan;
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

The human gates are PRD approval, definition approval, and acceptance. The
definition approval also authorizes the issue plan once the independent
product and issue reviews pass; only the planning runner records that policy
approval, and it names the human decision as its basis. An agent never
records an approval itself.

In feature mode, leaves merge into the plan's integration branch after CI and
passing Chapter 6 and 7 evidence, and the human accepts the complete feature
once, on its pull request to `main`, whenever the package profile, its factors,
or any leaf requires acceptance. Leaf mode keeps one acceptance per leaf.

The Chapter 6 receipt holds only Chapter 6 evidence. The evidence contract also
requires `documentation_review` and `human_acceptance`, but later gates own
them: the Chapter 7 receipt and the recorded human acceptance. Do not record
either in the Chapter 6 receipt.

Chapter 6 confidence is categorical rather than a percentage. Complete,
independent, same-anchor evidence is `high/pass`. Justified not-applicable
evidence or a declared limitation is `medium/escalate` and requires an explicit
human decision. Missing, failed, skipped, malformed, non-independent, or
wrong-anchor evidence is `low/block`. An agent cannot waive either outcome.

The human records the decision on an escalation with `/accept-limitations`. It
writes `ISSUE-<number>-limitations.json`, which names the exact limitations,
the receipt digest, the review anchor, the human, and the reason. It is valid
only for that receipt and that code, and it never covers `low/block`. The
assessment stays `medium/escalate`. The delivery runner trusts a decision only
on the pushed leaf branch, and blocks a chapter whose session changed one.

A `risk:low` or `risk:medium` label permits an acceptance waiver only when the
approved profile and factors also make human acceptance unnecessary. Security, privacy,
authorization, migration, production, infrastructure, destructive data,
hardware, significant, and critical changes retain the human gate. Acceptance
must be a structured human-supplied receipt bound to the issue and exact head.

Workflow profiles are `trivial`, `standard`, `significant`, and `critical`.
Agents may escalate a profile. They must not lower a computed profile without
the recorded human exception introduced by Chapter 1. A leaf profile is
computed from the factors of the leaf's own scope; that is not a reduction of
the package profile, which still governs feature acceptance. Until profile assessment
is implemented, a missing or unknown profile resolves to `critical`.
