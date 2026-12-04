# Security scanning boundary

Security verification has three modes:

1. `evidence-only`: inspect existing reports without executing a scanner;
2. `passive`: inspect repository files, lockfiles, workflows, SBOMs, or built
   artifacts without contacting an application target;
3. `active`: send probes, fuzzing input, or exploit-like traffic to a running
   target.

Chapters may run evidence-only and passive checks in their authorized checkout.
Active checks require a separate human authorization that names the owner,
exact target, environment, allowed techniques, rate and budget limits, start
and expiry, evidence retention, and emergency stop. A repository label, normal
AFK permission, or generic test authorization is not active-scan permission.

Never actively scan production by default. Never infer ownership of a domain,
IP address, cloud account, or external integration. Nuclei, Strix, DAST,
fuzzing against a service, and exploit reproduction are active even when the
tool describes itself as automated validation.

Use pinned scanner versions and trusted rules or templates. Record scanner
version, mode, target or artifact, command, result, report, advisory database
timestamp where applicable, skipped checks, and limitations. Redact secrets.
Every exception needs a finding identifier, owner, reason, and expiry. An
expired exception fails closed.
