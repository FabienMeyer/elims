---
id: CHANGE-001
title: Shared logging rules for ELIMS components
status: draft
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-07
policy_version: 1.5.0
factors:
  - cross-component
  - deployment
  - privacy
  - production
  - public-behavior
  - security
recommended_profile: critical
workflow_profile: critical
profile_override_by: null
profile_override_at: null
profile_override_reason: null
related_prd: docs/product/requirements/approved/PRD-001-logging-rules.md
---

## Desired outcome

All ELIMS components follow one documented set of logging rules. The rules
define which data a log event must contain and which data it must never
contain. An automated check finds log events that do not obey the rules.

## Affected users and value

- **ELIMS developers (primary):** get log events with the same structure in
  each component. This makes it easier to understand what the frontend,
  backend, CLI, and packages do.
- **Operators and administrators (secondary):** can read production log
  events and be sure that they do not contain credentials or personal data.
- **Laboratory context:** ELIMS is a laboratory information management system
  for electronic characterization laboratories. Laboratory data is measurement,
  sample, and instrument data. It is not patient data.
- **Automated log consumers (indirect):** receive JSON log events on standard
  output with a stable structure.

## Externally observable behavior

- A developer can read one document that states the logging rules for every
  ELIMS component.
- Log events do not contain credentials or personal data in any environment.
- A developer can follow one action from the frontend to the backend through a
  shared correlation identifier.
- Production log events are JSON on standard output.
- An automated check reports a log event that contains forbidden data or does
  not have a required field.

## Affected components

The rules apply to all components: `frontend/`, `backend/`, `packages/elims-cli`,
and the other packages in `packages/`. At this time, only `backend/app/logging.py`
writes log events. It writes structlog JSON events to standard output.

## Reversibility and blast radius

- **Reversibility:** high. The rules and the check are documentation and
  verification evidence. They do not change stored data.
- **Blast radius:** all components. A rule that is too strict can block
  delivery of later changes. A rule that is too weak can let forbidden data
  into production log events.

## Data, security, privacy, deployment, infrastructure, and hardware effects

- **Security:** the rules prevent credentials, tokens, and connection strings
  in log events.
- **Privacy:** the rules prevent personal data in log events in all
  environments. Pseudonymous user identifiers and client IP addresses are
  personal data and are forbidden.
- **Production:** the rules define the production log output format: JSON on
  standard output.
- **Deployment:** yes. Container output of the `backend` and `migrate`
  services changes to JSON log events. Their start commands change to ELIMS
  entry points. `elims-utils` needs a new minor release
  with the optional extra `logging`. A new CI job joins `ci-ok`.
- **Public behavior:** yes. The backend replaces the `X-Request-ID` response
  header with `X-Correlation-ID` and accepts `X-Correlation-ID` on requests.
- **Infrastructure:** none for this change. No log collector is selected.
  Docker keeps the current `json-file` rotation.
- **Hardware:** not applicable to this delivery. The delivery changes no
  instrument behavior, and the instrument packages do not write log events.
  Laboratory and instrument data is permitted in log events. Reassess when
  the instrument packages start to write log events.
- **Data:** none. The change does not change stored data or the schema.

## Assumptions and unknowns

- **Confirmed:** on 2026-12-06, the owner explicitly confirmed the six
  factors and "hardware: not applicable to this delivery".
- **Accepted risk:** ELIMS does not need to follow a regulatory frame for logging
  now, for example ISO/IEC 17025, GxP, or 21 CFR Part 11. SPEC-001 records the
  reassessment condition.
- **GDPR:** PRD-001 uses the GDPR definition of personal data and forbids this
  data in log events. This change makes no claim about GDPR conformance.
- **Added after product review (2026-12-06):** the factors `deployment` and
  `public-behavior`. The re-run assessment under policy 1.5.0 gives the same
  profile and the same minimum evidence contract.
- **Re-assessment under policy 1.6.0 (2026-12-06):** policy 1.6.0 is now
  committed. `assess_change.py` with the six factors gives `critical`, no
  override, and the same evidence contract. The new item
  `hardware_validation` is `false`. The brief, PRD, specification, and ADR
  keep `policy_version: 1.5.0`, because the result is the same.

- **Added after product review (2026-12-07):** the [threat model](threat-model.md),
  which the `critical` profile requires. ADR-001 contains the rollback plan.

## Workflow assessment

- **Factors:** `cross-component`, `deployment`, `privacy`, `production`,
  `public-behavior`, `security`
- **Recommended profile:** `critical`
- **Selected profile:** `critical`
- **Policy version:** 1.5.0
- **Profile reduction:** None.

## Minimum evidence contract

| Evidence | Required | Rationale |
| --- | --- | --- |
| Focused tests | Yes | Required for all profiles. |
| Regression tests | Yes | Required for profiles above `trivial`. |
| System validation | Yes | Required for `significant` and `critical`. |
| Browser validation | No | The `user-interface` factor does not apply. |
| Security review | Yes | Required for `critical`; the `security` factor applies. |
| Migration validation | No | The `migration` factor does not apply. |
| Rollback validation | Yes | Required for `critical`. |
| Performance validation | No | The `performance` factor does not apply. |
| Operational validation | Yes | Required for `critical`; the `production` factor applies. |
| Documentation review | Yes | Required for profiles above `trivial`. |
| Human acceptance | Yes | Required for `critical`. |

## Open decisions

| Decision | Owner | State | Resolution |
| --- | --- | --- | --- |
| PRD scope | Fabien Meyer | Decided | Rules and an automated check. Existing components are brought into conformance by later PRDs. |
| Forbidden data | Fabien Meyer | Decided | Credentials and personal data. |
| Production output for automated processing | Fabien Meyer | Decided | JSON on standard output. No log collector is selected. |
| Forbidden-data rules by environment | Fabien Meyer | Decided | The rules apply in all environments, development included. |
| Pseudonymous user identifiers and client IP addresses | Fabien Meyer | Decided | Both are personal data and are forbidden. |
| Correlation scope | Fabien Meyer | Decided | From the frontend to the backend. CLI runs are not included. |
| Laboratory, sample, and result data in log events | Fabien Meyer | Decided | Permitted. |
| Rule coverage | Fabien Meyer | Decided | ELIMS code only. MariaDB, Nginx, Traefik, Grafana, and Prometheus logs are excluded. |
| Regulatory frame | Fabien Meyer | Decided | Accepted risk on 2026-12-06: no frame now. Reassess when a frame is selected. Recorded in SPEC-001. |
| Audit trails excluded | Fabien Meyer | Decided | Audit trails are out of scope. |
| CLI log stream | Fabien Meyer | Decided | The CLI writes log events to standard error. |

## Related documents

- [Product vision](../../vision.md)
- [Product and engineering principles](../../principles.md)
- [Observability](../../../operations/observability.md)
- [CHANGE-001 threat model](threat-model.md)
- [PRD-001 Shared logging rules](../../requirements/approved/PRD-001-logging-rules.md)
- Backend logging: `backend/app/logging.py`

```yaml
context-report:
  input-files: 22
  input-bytes: 45851
  estimated-input-tokens: 11463
  output-bytes: 7854
  estimated-output-tokens: 1963
  exact-context-used: unavailable
```
