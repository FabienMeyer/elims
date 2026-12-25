---
id: PRD-001
title: Shared logging rules for ELIMS components
status: approved
owner: Fabien Meyer
created: 2026-12-06
updated: 2026-12-06
approved_by: Fabien Meyer
approved_at: 2026-12-06
frozen: false
frozen_by: null
frozen_at: null
freeze_reason: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_specifications: []
related_prds: []
related_change_brief: docs/product/changes/CHANGE-001/brief.md
policy_version: 1.5.0
workflow_profile: critical
---

## Executive summary

ELIMS has no shared rules for log events. Only the backend writes log events
at this time. The frontend, the CLI, and the packages write none. This PRD
defines one set of logging rules for all ELIMS components. The rules state the
required fields, the log levels, the forbidden data, the output streams, and
the correlation from the frontend to the backend. An automated check finds
log events that do not obey the rules before a change is merged.

Later PRDs use these rules to give developers readable development logs, to
make production logs safe and structured, and to add frontend diagnostics.

## Problem statement

Developers cannot easily see what each ELIMS component does. There is no
common structure for log events, so each component can log in a different
way. There is no rule that prevents credentials or personal data in log
events, and no check finds them. A developer cannot follow one frontend action
into the backend log events that it causes.

## Background and evidence

- ELIMS is a laboratory information management system for electronic
  characterization laboratories. Its laboratory data is measurement, sample,
  and instrument data.
- `backend/app/logging.py` writes JSON log events to standard output with
  structlog. Each request gives one `http_request` event with the method,
  route template, status, duration, and a generated `request_id`. The backend
  returns the `request_id` in the `X-Request-ID` response header. A failed
  request logs only the error type.
- `packages/elims-cli` is a Typer command group. It writes no log events.
- `packages/elims-com`, `elims-database`, `elims-instruments`, and
  `elims-utils` write no log events.
- `frontend/src` writes no log events.
- Docker keeps container output as rotated `json-file` logs. The stack
  collects Prometheus metrics. It does not collect logs.
- Authentication is not configured. Production business routes are closed.

## Users and stakeholders

| User or stakeholder | Need or interest | Impact |
| --- | --- | --- |
| ELIMS developer | Understand what each component does from log events that have the same structure. | High |
| Operator or administrator | Read production log events without exposure to credentials or personal data. | Medium |
| Automated log consumer | Parse production log events with a stable structure. | Medium |
| Laboratory personnel | Keep their personal data out of log events. | Medium |
| Reviewer | Verify that log events obey the rules with automated evidence. | Medium |

## Goals

- One documented set of logging rules applies to all ELIMS components.
- Log events contain no credentials and no personal data in any environment.
- A developer can follow one frontend action into the backend log events that
  it causes.
- Production log events are machine-readable.
- An automated check finds log events that break the rules before a change is
  merged.

## Non-goals

- Readable development output format. A sibling PRD covers it.
- Changes to the log events that components write today. Sibling PRDs bring
  each component into conformance.
- The destination of frontend log events. The frontend-diagnostics PRD covers
  it.
- A log collector, log shipping, or log retention policy.
- Audit trails, which record who changed which laboratory record.
- Logs from third-party services: MariaDB, Nginx, Traefik, Grafana, and
  Prometheus.
- Metrics and distributed tracing.
- A claim of conformance to a regulatory frame.

## User journeys and use cases

1. **Add a log event.** A developer adds a log event to a package. The
   developer reads the logging rules, gives the event a stable name, and puts
   the variable values in named fields. The automated check passes.
2. **Stop a leaked token.** A developer adds a log event that contains an
   access token. The automated check reports the rule and the location. The
   change cannot be merged until the developer removes the token.
3. **Follow a frontend action.** A developer starts an action in the frontend.
   The developer finds the correlation identifier of the action and uses it to
   find all backend log events that the action caused.
4. **Process production logs.** An automated consumer reads backend output in
   production. Each line is one JSON log event with the required fields.
5. **Use the CLI in a script.** An operator sends the result of a CLI command
   to another program. Log events go to standard error, so the result on
   standard output stays clean.

## Terms and domain language

| Preferred term | Definition | Synonyms or deprecated terms | Scope and source |
| --- | --- | --- | --- |
| Log event | One record that an ELIMS component writes to describe what it does. | Log line, log message, log entry | PRD-001 |
| Logging rules | The documented rules that all ELIMS log events must obey. | Logging policy, logging conventions | PRD-001 |
| ELIMS component | Code in `frontend/`, `backend/`, or `packages/` of this repository. | Module, part | PRD-001 |
| ELIMS process | An ELIMS component that runs as an operating-system process: the backend or the CLI. | Service | PRD-001 |
| Event name | A stable identifier for the type of a log event, without variable values. | Event key, message | PRD-001 |
| Credential | A secret that gives access: a password, token, key, cookie, authorization header, or connection string that contains a secret. | Secret | PRD-001 |
| Personal data | Data that identifies a natural person directly or indirectly, as GDPR defines it. It includes names, email addresses, pseudonymous user identifiers, and client IP addresses. | PII | PRD-001; owner decision |
| Laboratory data | Measurement, sample, result, and instrument data from electronic characterization work. | Lab data, measurement data | PRD-001 |
| Correlation identifier | A value that all log events caused by one frontend action share. | Request ID, trace ID | PRD-001 |

Scenario tests for the terms:

- **Laboratory data, normal:** a log event records the voltage limit of a
  source-measure unit. This is laboratory data. It is permitted.
- **Laboratory data, boundary:** a measurement record contains the name of the
  operator. The name is personal data. It is forbidden, also when it is part of
  laboratory data. See the assumptions.
- **Credential, normal:** a log event contains a database password. It is
  forbidden.
- **Credential, boundary:** a log event contains a database URL without a
  password. It is not a credential. The host name is permitted.
- **Personal data, boundary:** a log event contains a pseudonymous user
  identifier only. It is personal data. It is forbidden.
- **Correlation identifier, boundary:** a backend request that does not come
  from the frontend, for example a health probe, still gets a correlation
  identifier. No frontend log event shares it.

## Product requirements

| ID | Requirement | Priority | Rationale |
| --- | --- | --- | --- |
| PR-01 | ELIMS must have one documented set of logging rules that applies to every ELIMS component. | Must | One source of rules gives the same log structure in all components. |
| PR-02 | Each log event must contain a UTC timestamp, a log level, the ELIMS component name, and an event name. | Must | Developers and automated consumers need these fields to filter and order log events. |
| PR-03 | The logging rules must define a fixed set of log levels and the meaning of each level. | Must | Each component must use a level for the same purpose. |
| PR-04 | A log event should keep variable values in named fields, not in the event name. | Should | Stable event names make log events easy to search and count. |
| PR-05 | A log event must not contain a credential in any environment. | Must | A leaked credential gives access to ELIMS or its services. |
| PR-06 | A log event must not contain personal data in any environment. | Must | Owner decision: personal data stays out of log events, also in development. |
| PR-07 | A log event must not contain a raw request body, a raw response body, or a full query string. | Must | These values can contain credentials or personal data. |
| PR-08 | All log events that one frontend action causes in the frontend and in the backend must contain the same correlation identifier. | Must | A developer must be able to follow one action from the frontend into the backend. |
| PR-09 | An ELIMS process that runs in the production environment must write each log event as one JSON object on one line. | Must | Automated consumers must be able to parse production output. |
| PR-10 | The backend must write its log events to standard output. | Must | Container platforms collect standard output. |
| PR-11 | The CLI must write its log events to standard error. | Must | Command results on standard output must stay free of log events. |
| PR-12 | An automated check must report each log event that breaks PR-02, PR-05, PR-06, or PR-07 before a change is merged. | Must | Written rules alone do not prevent drift or leaks. |

Priority values are `Must`, `Should`, `Could`, or `Won't` for this release.

## Quality expectations

| ID | Expectation | Measure or threshold |
| --- | --- | --- |
| QE-01 | The check finds forbidden data. | The check reports 100% of the examples in a reference set of credentials and personal data. The specification defines the set. |
| QE-02 | The check does not reject permitted data. | The check reports 0 violations for a reference set of permitted log events, laboratory data included. |
| QE-03 | The check report does not expose forbidden data. | 0 check reports contain the forbidden value. Each report names the rule and the location. |
| QE-04 | Production output is machine-readable. | 100% of production log lines from the backend and the CLI parse as one JSON object each. |
| QE-05 | Correlation is complete. | 100% of backend log events caused by a frontend action in system validation contain the correlation identifier of that action. |
| QE-06 | A developer can find each rule. | All rules are in one document. Each rule has an identifier and at least one example. |
| QE-07 | The rules are clear. | The rules document uses STE-assisted language and passes the documentation review. |

## Scope

### Included

- One logging rules document for all ELIMS components.
- Required fields, log levels, event names, and named fields.
- Forbidden data: credentials, personal data, raw bodies, and full query
  strings, in all environments.
- Correlation from the frontend to the backend.
- The production output format for ELIMS processes.
- The log streams of the backend and the CLI.
- An automated check that runs before a change is merged.

### Excluded

- Readable development output: sibling PRD "Readable development logs for
  Python components".
- Conformance of existing and new backend and CLI log events: sibling PRD
  "Safe, structured production logs".
- The destination of frontend log events: sibling PRD "Frontend diagnostics".
- Correlation for CLI runs and instrument communication.
- Log collection, shipping, and retention.
- Audit trails.
- Logs from third-party services.
- Regulatory conformance claims.

## Size assessment

- **Primary outcome:** all ELIMS components share one set of logging rules,
  and an automated check enforces the safety and structure rules.
- **Independently valuable:** yes. The rules and the check prevent unsafe log
  events in all later work, also before a sibling PRD is delivered.
- **Product requirements:** 12 (maximum 12 without an approved exception)
- **Quality expectations:** 7 (maximum 8 without an approved exception)
- **Sibling outcomes excluded or deferred:** readable development logs for
  Python components; safe, structured production logs; frontend diagnostics.
- **Dependencies on sibling PRDs:** none. The sibling PRDs depend on this PRD.
- **Size result:** pass
- **Approved exception:** None.

## Assumptions

- When a value is both laboratory data and personal data, the personal-data
  rule applies, and the value is forbidden. This follows from PR-06, but the
  owner has not stated it explicitly.
- A frontend action that reaches the backend does so through the backend HTTP
  API.
- Health probes and other requests that do not come from the frontend still
  get a correlation identifier.
- The CLI and the backend use the same `development`, `test`, and
  `production` environment names.

## Constraints

- The rules apply only to code in this repository.
- Authentication is not configured. No user identity is available to log
  events, and PR-06 forbids user identifiers in all cases.
- Docker keeps the current `json-file` log rotation. This PRD does not change
  it.
- The rules must not require a log collector.

## Dependencies

- No dependency on a sibling PRD.
- PR-08 needs a frontend action that calls the backend HTTP API.

## Risks and mitigations

| Risk | Likelihood | Impact | Product response or decision needed |
| --- | --- | --- | --- |
| The check misses a credential or personal data, and the team trusts it too much. | Medium | High | QE-01 reference set. Security review for each change that adds log events. |
| The check rejects permitted laboratory data and slows delivery. | Medium | Medium | QE-02 reference set with laboratory data. |
| The forbidden-data rules hide information that developers need to find a fault, for example exception messages. | High | Medium | Open question on exception messages and stack traces. |
| Current backend log events do not obey PR-02, so the check fails at once when it starts. | High | Medium | Open question on the start of the check. |
| A regulatory frame adds rules later. | Medium | Medium | Open question on the regulatory frame. |

## Success measures

| Measure | Current baseline | Target | Evaluation method |
| --- | --- | --- | --- |
| Documented logging rules | None | One rules document for all components | Documentation review |
| Changes checked before merge | 0% | 100% of pull requests | CI history |
| Forbidden data in a sample of production log events | Not measured | 0 occurrences | Operational validation of a log sample |
| Frontend actions traceable into the backend | 0% | 100% in system validation | System validation journey |

## Rollout and adoption considerations

- The backend is the only component that writes log events today. Its events
  do not yet have the component name that PR-02 requires.
- Sibling PRDs bring the backend and the CLI into conformance. The PRD for
  safe, structured production logs uses these rules as its acceptance
  baseline.
- The check must not block unrelated delivery while existing components are
  not yet in conformance. The open question below records this decision.
- Developers must know where the rules document is. The project
  documentation must link to it.

## Open questions

1. **Regulatory frame.** Does ELIMS need to follow a regulatory frame, for
   example ISO/IEC 17025? A frame can add logging rules.
2. **Start of the check.** Before sibling PRDs bring existing log events into
   conformance, does the check block a merge, report only, or apply only to
   new log events?
3. **Exception messages and stack traces.** Can a log event contain an
   exception message or a stack trace, if the check finds no forbidden data in
   it? Or can it contain only the error type, as the backend does today?
4. **Hardware and deployment factors.** Will the instrument packages log
   instrument communication, and will a new log setting be necessary? Either
   adds a factor to CHANGE-001. Neither changes the `critical` profile.

## Product decisions

| Date | Decision | Decision maker | Rationale |
| --- | --- | --- | --- |
| 2026-12-06 | Work bottom-up. Shape the logging rules before each component outcome. | Fabien Meyer | Each layer uses the layer below it. Shared rules prevent rework in sibling PRDs. |
| 2026-12-06 | This PRD covers the rules and an automated check. Existing components are brought into conformance later. | Fabien Meyer | Rules without a check can drift. Conformance is a separate outcome. |
| 2026-12-06 | Credentials and personal data are forbidden in log events. | Fabien Meyer | Safety and privacy. |
| 2026-12-06 | The forbidden-data rules apply in all environments. | Fabien Meyer | Development logs must also be safe. |
| 2026-12-06 | Pseudonymous user identifiers and client IP addresses are personal data and are forbidden. | Fabien Meyer | GDPR treats them as personal data. |
| 2026-12-06 | Laboratory data is permitted in log events. | Fabien Meyer | Developers need measurement and instrument context. |
| 2026-12-06 | Correlation goes from the frontend to the backend. CLI runs are not included. | Fabien Meyer | Frontend-to-backend journeys are the main diagnostic need. |
| 2026-12-06 | Production output is JSON on standard output. No log collector is selected. | Fabien Meyer | A stable contract is enough for automated processing now. |
| 2026-12-06 | The CLI writes log events to standard error. | Fabien Meyer | Command results stay clean for scripts. |
| 2026-12-06 | The rules cover ELIMS code only. | Fabien Meyer | Third-party service logs are out of scope. |
| 2026-12-06 | Audit trails are out of scope. | Fabien Meyer | Audit trails are a different capability from diagnostic logs. |
| 2026-12-06 | The regulatory frame is an open question. | Fabien Meyer | It needs more information. |

## Approval

Not approved. This PRD waits for human PRD approval by the owner. Approval of
this PRD does not authorize specification approval, architecture approval, or
implementation.

## Related documents

- [CHANGE-001 change brief](../../changes/CHANGE-001/brief.md)
- [Product vision](../../vision.md)
- [Product and engineering principles](../../principles.md)
- [Observability](../../../operations/observability.md)

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 22
  input-bytes: 45851
  estimated-input-tokens: 11463
  output-bytes: 18354
  estimated-output-tokens: 4589
  exact-context-used: unavailable
```
