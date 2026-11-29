---
id: PRD-002
title: Shared logging API and event pipeline in elims-utils
status: approved
owner: Fabien Meyer
created: 2026-11-27
updated: 2026-11-28
approved_by: Fabien Meyer
approved_at: 2026-11-28
frozen: false
frozen_by: null
frozen_at: null
freeze_reason: null
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
related_specifications: [SPEC-003]
related_prds:
  - PRD-001
---

## Executive summary

ELIMS Python code has no shared way to write log events. This PRD defines the
first part of one: the **logging capability**. It is a small, framework-independent
API in `elims-utils`. Developers of the backend, the domain packages, and
`elims-cli` use it to write log events in one style and one event shape. The
underlying logging library stays hidden from them. All code in one process
writes through one pipeline, and each scope can carry its own context. A failed
output never stops the work that writes the event.

This PRD is one of six outcomes that came from decomposing the original
logging idea (see Size assessment). It covers only the core API and pipeline.
Protection of sensitive data, configuration and terminal output, backend
adoption, log files, and Grafana search belong to sibling outcomes.

The owner decided that ELIMS must not mix two logging libraries, and prefers
structlog, which the backend already uses. The architecture stage makes the
final choice. This PRD states what ELIMS must achieve. It does not choose how to
build it.

## Problem statement

ELIMS has no shared logging capability. Because of this:

- Each component that logs can use its own style and format. Events from
  different components are difficult to read and to search together.
- Consumers that import a logging library directly make a later change of
  library expensive.
- Context, such as a request identifier, exists only in the backend request
  log. Events from the packages cannot be linked to the workflow that caused
  them.
- A library that logs through the standard Python `logging` module is not part
  of the backend's pipeline.

## Background and evidence

The statements below come from reading the repository on 2026-11-27. They are
facts about the current code, not decisions.

- `backend/app/logging.py` uses structlog. It writes JSON events to standard
  output at level INFO and above, with an ISO 8601 UTC timestamp and the level.
- The backend binds a generated `request_id` to each HTTP request.
- `backend/app/alembic/env.py` configures the standard Python `logging` module
  from a file.
- No package in `packages/` contains logging code. No code in the repository
  uses loguru.
- `elims-utils` version 1.0.2 has one public function, `utc_now`, and no
  runtime dependency. Its architecture document states that it contains
  generic helpers only, and no business models, transport contracts,
  persistence logic, or application configuration.
- Docker keeps the output of each container in at most 3 files of 10 MB
  (`json-file` driver), so a container that writes to standard output is
  already collected.

Evidence about log volume, incidents, or current problems that users report is
not available.

## Users and stakeholders

| User or stakeholder | Need or interest | Impact |
| --- | --- | --- |
| Developers of ELIMS domain packages | Write log events in one way, with no logging setup code and no direct dependency on a logging library. | High. Direct users. |
| Developers of the ELIMS backend | Use the same capability as the packages, with one pipeline for the process. | High. Direct users. |
| Developers of `elims-cli` | Use the same capability. | Medium. |
| Reviewers and auditors | Trace one workflow across components through shared context. | Medium. Traceability principle. |
| Administrators and operators | Receive events with one shape. Know when an output fails. | Medium. |
| Frontend developers | Produce events with the same shape, so that frontend and backend events can be correlated later. | Low. Indirect. |

## Goals

- Give all ELIMS Python code one way to write log events, with one event shape.
- Keep consumers independent of the underlying logging library.
- Let a reviewer trace a workflow through context in log events.
- Keep the work running when a log output fails.

## Non-goals

- Protect sensitive data in log output. Sibling outcome B covers it.
- Set the level, select outputs, or format terminal output. Sibling outcome A2
  covers it.
- Move the backend to the logging capability. Sibling outcome C covers it.
- Write log files. Sibling outcome D covers it.
- Configure Grafana, a log store, or a log collector. Sibling outcome E covers
  the development stack. Production is outside all current outcomes.
- Build logging for the browser part of the frontend. A separate PRD must
  cover it. This PRD only requires a documented event shape.
- Choose the underlying logging library. The architecture stage decides.
- Replace the audit history of records. Record history belongs to PRD-001. Log
  events are not audit records.

## User journeys and use cases

1. **Write an event from a package.** A domain package developer writes a log
   event with a fixed message and named fields. The developer does not import
   the underlying logging library and does not configure outputs.
2. **Use one pipeline in a process.** The backend, a domain package, and
   `elims-cli` run in one process. Their events leave through one pipeline with
   one event shape.
3. **Trace a workflow.** A caller attaches context fields to a scope. Every
   event that code writes in that scope carries those fields. A reviewer finds
   all events of one workflow.
4. **Keep scopes apart.** Two scopes run at the same time. Each event carries
   only the context of its own scope.
5. **Capture third-party events.** A third-party library writes an event
   through the standard Python `logging` module. The event leaves through the
   same pipeline.
6. **Survive an output failure.** The output is closed or not available. The
   instrument operation or API request continues. The logging capability
   reports the problem once and continues to write to the other outputs.

## Terms and domain language

| Preferred term | Definition | Synonyms or deprecated terms | Scope and source |
| --- | --- | --- | --- |
| Logging capability | The set of behavior that `elims-utils` supplies so that Python code can write log events. It is not a specific library or class. | Logging wrapper (the draft file name only) | This PRD. Owner idea of 2026-11-27. |
| Log event (event) | One record that code writes about something that happened, with a level, a message, a time, and named fields. | Log line, log record, log entry | This PRD. |
| Event shape | The fields that every log event contains, and the meaning of each field. | Log schema, log format | This PRD. The shape is independent of how the terminal or a file shows it. |
| Component | The part of ELIMS that writes an event, for example a package name or the backend. | Logger name, source | This PRD. |
| Scope | A bounded unit of work, such as one HTTP request or one instrument operation, in which a caller attaches context fields. | Context, session | This PRD. |
| Context field | A named field that a caller attaches to a scope and that every event in the scope carries. | Bound field, extra field | This PRD. |
| Pipeline | The one path that every log event follows in a process, from the code that writes it to its outputs. | Logging setup | This PRD. |
| Output | A destination of the pipeline, such as standard output. | Sink, handler, target | This PRD. |
| Underlying logging library | The third-party or standard-library code that the capability uses to build the pipeline. Consumers must not depend on it. | Backend library | This PRD. The architecture stage chooses it. |
| Consumer | Code that writes events through the logging capability: the backend, a domain package, or `elims-cli`. | Caller (when it writes events) | This PRD. |

Scenario tests of the terms:

- **Scope, normal.** The backend handles one HTTP request and attaches a request
  identifier. All events of that request carry it. **Scope, boundary.** Two
  requests run at the same time. Each event carries only its own request
  identifier.
- **Event shape, normal.** The backend and a package write events with the same
  fields. **Event shape, boundary.** A third-party library writes through the
  standard Python `logging` module. Its event follows the same shape.
- **Output, normal.** The pipeline writes an event to standard output. **Output,
  failure.** Standard output is closed. The event is lost, the operation
  continues, and the capability reports the failure once.
- **Component, boundary.** A third-party library writes an event. The component
  is the logger name that the library uses.

## Product requirements

| ID | Requirement | Priority | Rationale |
| --- | --- | --- | --- |
| PRD-002-R01 | The `elims-utils` package must supply the logging capability for use by the backend, the domain packages, and `elims-cli`. | Must | Owner decision. First consumers (owner answer). |
| PRD-002-R02 | A consumer must be able to write log events without a direct dependency on the underlying logging library. | Must | Owner goal: hide the library. A later change of library must not change consumers. |
| PRD-002-R03 | All Python code in one process must write log events through one pipeline. | Must | Owner decision not to mix two logging libraries. One pipeline gives one configuration and one context. |
| PRD-002-R04 | A package that uses the logging capability must not change the logging configuration of the application that imports it. | Must | Only the application knows the correct outputs. Prevents conflicting setups. |
| PRD-002-R05 | Events that code writes through the standard Python `logging` module must go through the same pipeline. | Must | Owner chose a standard-library bridge. Third-party libraries and Alembic use this module. |
| PRD-002-R06 | By default, the pipeline must write log events to standard output. | Must | Owner decision of 2026-11-28. Matches the current backend and container log collection. |
| PRD-002-R07 | ELIMS must document one event shape in which each event contains the time of the event with its time zone, the log level, and the component that wrote it. | Must | Owner decision: shared event shape for the frontend. Supports filtering and traceability. |
| PRD-002-R08 | A caller must be able to attach context fields to all events in a scope. | Must | Owner chose bound context. Example: a request or an instrument operation. |
| PRD-002-R09 | Context of one scope must not appear in events of another scope that runs at the same time. | Must | The backend handles concurrent requests. Wrong context breaks traceability. |
| PRD-002-R10 | A failure or unavailability of an output must not stop, fail, or delay the operation that writes the event. | Must | Owner decision (Q8, Q11). An instrument operation or an API request must continue. |
| PRD-002-R11 | The logging capability must report the failure of an output once on standard error, and must continue to write to the outputs that still work. | Must | Owner decision (Q8). An operator must know that events are missing. |
| PRD-002-R12 | The existing public API of `elims-utils` must stay unchanged, and the new public API must follow the documented versioning and changelog rules of `elims-utils`. | Must | Owner success measure: compatibility. |

## Quality expectations

| ID | Expectation | Measure or threshold |
| --- | --- | --- |
| PRD-002-Q01 | Each requirement with priority `Must` is verified by automated tests. | Every `Must` requirement has at least one automated test. The project minimum of 80% coverage applies. |
| PRD-002-Q02 | The repository detects direct use of the underlying logging library outside `elims-utils` automatically. | An automated check fails when code outside `elims-utils` imports the underlying logging library. Owner success measure. Makes R02 verifiable. |
| PRD-002-Q03 | Context isolation is proved under concurrent scopes. | A test runs at least two scopes at the same time and shows that no event carries the context of the other scope (R09). |
| PRD-002-Q04 | Output failures are tested. | A test with a failed output and a test with an unavailable output show that the operation completes with no delay that the test can detect (R10, R11). |
| PRD-002-Q05 | The logging capability is documented beside the code. | The documentation describes use, the event shape, context scopes, the standard-library bridge, the default output, and how a package must avoid changing the application configuration. |
| PRD-002-Q06 | The package stays independently buildable and testable. | `elims-utils` builds and passes its tests alone, with strict type checks. |

## Scope

### Included

- A logging API in `elims-utils` for Python code, usable by the backend, the
  domain packages, and `elims-cli`.
- One pipeline per process, with the underlying logging library hidden from
  consumers.
- Standard output as the default output.
- One documented event shape with time, level, and component.
- Context fields in a scope, with isolation between concurrent scopes.
- The standard Python `logging` bridge.
- Defined behavior when an output fails.
- An automated check against direct use of the underlying logging library.

### Excluded

- Protection of sensitive data (sibling outcome B).
- Setting the level and outputs, terminal formatting, color, and `NO_COLOR`
  (sibling outcome A2).
- Moving the backend to the logging capability, and the request identifier
  header behavior (sibling outcome C).
- Rotating log files (sibling outcome D).
- Grafana log search, log store, and log collector in the development stack
  (sibling outcome E).
- Logs from the browser, and any production log search or retention policy.

## Size assessment

- **Primary outcome:** Developers write log events through one hidden-library
  API, one pipeline, and one event shape, with scoped context and safe output
  failure.
- **Independently valuable:** Yes, for package and `elims-cli` developers. A
  product owner can prioritize, defer, or withdraw it independently of the
  sibling outcomes. The adoption constraint below limits when consumers may use
  it. It does not tie it to a sibling's scope.
- **Product requirements:** 12 (maximum 12 without an approved exception)
- **Quality expectations:** 6 (maximum 8 without an approved exception)
- **Sibling outcomes excluded or deferred:**
  - **A2. Logging configuration and terminal output.** Level and output
    selection set in one place and without a code change, human-readable
    terminal output, color, and `NO_COLOR`. Draft R14 to R17 and R19 to R22.
    Open question Q10 (which terminals show color) belongs here.
  - **B. Sensitive-data protection in logs.** Credentials, tokens, personal
    data, request bodies, and query strings are masked in every output by
    default. Protection fails closed. Draft R40 to R53, Q02, and the accepted
    residual risk for names in free text. Needs a further split before
    shaping (about 14 draft requirements).
  - **C. Backend adoption.** The backend moves to the logging capability. It
    keeps the route template, the error type only, and `X-Request-ID`, and the
    request identifier becomes a context field. Draft R10 to R13 and R39.
  - **D. Rotating log files.** Off by default, location set by the operator, a
    default limit of 3 files of 10 MB, and an optional maximum age. Draft R18
    and R23 to R28.
  - **E. Log search in Grafana, development stack.** Backend and
    frontend-container events searchable with sign-in only, 15-day retention,
    and no manual setup. Draft R29 to R32 and R61. The architecture stage
    chooses the log store and the log collector.
- **Dependencies on sibling PRDs:** None. A2, B, C, D, and E depend on this
  PRD. C also depends on B and A2. E also depends on C. The dependencies are
  acyclic.
- **Size result:** pass
- **Approved exception:** None.

Siblings have no identifiers yet. Each receives an identifier when its own
Idea Shaper run starts. The original 61-requirement draft was never committed.
It is not in the git history, and no copy of its full text exists. SPEC-002
keeps most of its rules and decisions. The mapping above and the mapping table
below keep the decisions Q1 to Q15 traceable.

### Requirement ID mapping from the earlier PRD

The earlier PRD used `PRD-002-R01` to `PRD-002-R61` and `PRD-002-Q01` to
`PRD-002-Q07`. This revision reuses some of the same IDs with a different
meaning. Use this table to trace an earlier ID to this revision. Do not match
IDs by number. Open questions Q1 to Q15 keep their numbers (see Open
questions).

| Earlier ID | Earlier subject | This revision |
| --- | --- | --- |
| R01 | `elims-utils` supplies the logging capability | R01 |
| R02 | The backend can use the capability | R01 |
| R03 | Each domain package can use the capability | R01 |
| R04 | `elims-cli` can use the capability | R01 |
| R05 | No direct dependency on the underlying logging library | R02 |
| R06 | One pipeline in each process | R03 |
| R07 | A package does not change the application configuration | R04 |
| R08 | Standard Python `logging` events use the same pipeline | R05 |
| R09 | Automatic detection of direct library use | Q02 (quality expectation) |
| R10 to R13 | Backend adoption, route template, error type, `X-Request-ID` | Sibling outcome C |
| R14 to R17 | Level and output selection in one place and without a code change | Sibling outcome A2 |
| R18 | File output settings without a code change | Sibling outcome D |
| R19 to R22 | Terminal output, color, no color codes in machine outputs, color off | Sibling outcome A2 |
| R23 to R28 | File output, off by default, location, disk limit, defaults, maximum age | Sibling outcome D |
| R29 to R32 | Grafana availability, sign-in, and filters in the development stack | Sibling outcome E |
| R33 | Time with time zone in each event | R07 |
| R34 | Log level in each event | R07 |
| R35 | Component in each event | R07 |
| R36 | One documented event shape | R07 |
| R37 | Context fields in a scope | R08 |
| R38 | No context across concurrent scopes | R09 |
| R39 | Request identifier that the frontend also receives | Sibling outcome C |
| R40 to R53 | Protection of sensitive data | Sibling outcome B |
| R54 | An output failure does not stop or fail the operation | R10 |
| R55 | An unavailable output does not make the operation wait | R10 |
| R56 | Report an output failure once on standard error | R11 |
| R57 | Continue to write to the outputs that still work | R11 |
| R58 | Existing `elims-utils` public API unchanged | R12 |
| R59 | Versioning and changelog rules for new API | R12 |
| R60 | No dependency on the web framework | Constraints |
| R61 | 15-day retention in the development log store | Sibling outcome E |
| None | Default output is standard output | R06 (new) |
| Q01 | Automated tests for each `Must` requirement | Q01 |
| Q02 | Tests prove protection of sensitive data | Sibling outcome B |
| Q03 | Color is not the only signal | Sibling outcome A2 |
| Q04 | Documentation beside the code | Q05 (narrowed to this scope; sibling topics move with their outcomes) |
| Q05 | `elims-utils` is independently buildable and testable | Q06 |
| Q06 | Output failures are tested | Q04 |
| Q07 | Grafana setup check in the development stack | Sibling outcome E |
| None | Context isolation under concurrent scopes is tested | Q03 (new) |

## Assumptions

- A1. The logging capability adds new public API to `elims-utils`. This is a
  compatibility-relevant change.
- A2. "Standard output" means the process standard output stream. The owner
  chose it on 2026-11-28 as the default output until sibling outcome A2
  supplies output selection.
- A3. "Component" can be a package name, the backend, or the logger name of a
  third-party library. The specification stage defines how a component is set.
- A4. Standard-library events from third-party code carry the logger name of
  the library as their component.

## Constraints

- No consumer, including the backend, may adopt the logging capability before
  sensitive-data protection (sibling outcome B) is approved. Owner decision of
  2026-11-28. This keeps the fail-closed intent of the original draft.
- Safety, security, privacy, and data integrity are not optional.
- Credentials, tokens, private request data, and production secrets must stay
  out of source control, logs, tests, and generated evidence.
- `elims-utils` contains generic helpers only. It must not contain business
  models, transport contracts, persistence logic, or application configuration.
- The logging capability must not depend on the web framework.
- Consumers import the public API from `elims_utils`, not from internal
  modules.
- New responsibilities in `elims-utils` need an approved specification or
  architecture decision.
- The project uses Python 3.13.

## Dependencies

- The underlying logging library, which the architecture stage chooses. The
  owner prefers structlog.
- `elims-utils`, including its versioning and changelog rules.
- Sibling outcome B, as an adoption precondition (see Constraints). It is not a
  dependency of the capability's own behavior.

## Risks and mitigations

| Risk | Likelihood | Impact | Product response or decision needed |
| --- | --- | --- | --- |
| Two logging libraries run in one process, with two configurations and lost context. | Medium | High | R03. Owner decision not to mix libraries. |
| Context of one request appears in the events of another request. | Low | High | R09, Q03. |
| A new runtime dependency in `elims-utils` affects every consumer. | Medium | Medium | Q13. The architecture stage decides. |
| Log events are lost when an output fails. | Medium | Low | Accepted. Log events are not audit records (Q8). R11 tells the operator. |
| A consumer adopts the capability before sensitive-data protection exists and logs sensitive data. | Medium | High | The adoption constraint. Sibling outcome B must be approved first. |
| A package changes the application's logging configuration. | Medium | Medium | R04. |

## Success measures

| Measure | Current baseline | Target | Evaluation method |
| --- | --- | --- | --- |
| Direct imports of the underlying logging library outside `elims-utils` | 1 module (`backend/app/logging.py` imports structlog) | 0, when the backend adopts the capability (sibling outcome C) | Automated check (Q02). |
| Breaking changes to the existing `elims-utils` public API | Not applicable | 0 | Changelog and release review (R12). |
| Share of `Must` requirements with passing automated tests | 0% | 100% | Test report linked to requirement IDs. |
| Context leaks between concurrent scopes in tests | Not measured | 0 | Automated test (Q03). |

The original adoption measure (100% of Python components that log use the
capability) moves to sibling outcome C, because adoption waits for sibling
outcome B.

## Rollout and adoption considerations

- This PRD adds the logging capability to `elims-utils`. It does not move any
  consumer.
- No consumer adopts it until sibling outcome B is approved (see
  Constraints). The backend moves in sibling outcome C.
- Domain packages and `elims-cli` have no logging code today. They adopt the
  capability when they need to log, after sibling outcome B is approved.
- The release of `elims-utils` that adds the logging capability must document
  it in the changelog (R12).

## Open questions

Status values: **Open** needs an owner answer. **Closed** has an owner
decision. **Deferred** waits for a later stage. At this time no question is
open for this PRD.

- Q1. **Moved to sibling outcome C.** Backend adoption in the same release.
- Q2. **Moved to sibling outcome E.** Grafana setup for the development stack.
- Q3. **Moved to sibling outcome C.** Adoption target as a share.
- Q4 to Q6. **Moved to sibling outcome B.** Protected list, protection failure,
  and free text.
- Q7. **Moved to sibling outcome D.** File output limits.
- Q8. **Closed (owner approved).** A failed or unavailable output never stops,
  fails, or holds the operation (R10). The capability reports it once on
  standard error and continues with the other outputs (R11). Log events are
  not audit records.
- Q9. **Moved to sibling outcome A2.** Setting level and outputs without a code
  change.
- Q10. **Moved to sibling outcome A2.** Which terminals must show color.
- Q11. **Closed.** No time limit for logging applies at this stage. An output
  that is not available still must not make the operation wait (R10).
- Q12. **Moved to sibling outcome B.** Laboratory sample data is not sensitive
  at this stage.
- Q13. **Deferred to the architecture stage.** Can `elims-utils` take a runtime
  dependency on a logging library and stay inside its package boundary?
- Q14. **Deferred to the architecture stage.** Which logging library? The owner
  prefers structlog.
- Q15. **Moved to sibling outcome E.** Retention of 15 days in the development
  log store.

## Product decisions

| Date | Decision | Decision maker | Rationale |
| --- | --- | --- | --- |
| 2026-11-27 | The logging capability belongs in `elims-utils`. | Fabien Meyer | Original idea. |
| 2026-11-27 | The problem drivers are one logging style, a hidden library, safe logging, and traceability. | Fabien Meyer | Owner answer. |
| 2026-11-27 | The first consumers are the backend, the domain packages, and `elims-cli`. | Fabien Meyer | Owner answer. |
| 2026-11-27 | The frontend does not use the logging capability. ELIMS documents one event shape that the frontend can also produce. | Fabien Meyer | Owner answer. A Python package cannot run in the browser. |
| 2026-11-27 | ELIMS does not mix two logging libraries. The owner prefers structlog. The architecture stage confirms the library. | Fabien Meyer | Owner accepted the recommendation in the idea-shaping session. |
| 2026-11-27 | A failed or unavailable output never stops, fails, or holds the operation. The capability reports it once on standard error. | Fabien Meyer | Approved Q8. |
| 2026-11-27 | No time limit for logging applies at this stage. | Fabien Meyer | Answer to Q11. |
| 2026-11-28 | PRD-002 was frozen, then unfrozen and returned to draft for decomposition under the small-PRD workflow. Earlier decisions remain evidence. | Fabien Meyer | Explicit authorization to unfreeze. |
| 2026-11-28 | The logging idea splits into outcomes A1 (this PRD), A2, B, C, D, and E. This PRD covers A1. | Fabien Meyer | Confirmed decomposition in the idea-shaping session. |
| 2026-11-28 | A1 splits from A2, with no size exception. | Fabien Meyer | Chose "split A further" to meet the 12-requirement limit. |
| 2026-11-28 | No consumer, including the backend, may adopt the logging capability before sensitive-data protection (B) is approved. | Fabien Meyer | Chose to record this as a constraint. |
| 2026-11-28 | By default, the pipeline writes events to standard output. | Fabien Meyer | Answer to the default-output question. |
| 2026-11-28 | The 12-requirement set is accepted. R60 (no web-framework dependency) becomes a constraint. R39 (request identifier) moves to sibling outcome C. | Fabien Meyer | Accepted the merge. |
| 2026-11-28 | Sibling outcomes have no identifiers until each is shaped. This PRD keeps `PRD-002`. | Fabien Meyer | Chose to avoid renumbering and collisions with PRD-001. |
| 2026-11-28 | The automatic check against direct use of the underlying logging library (old R09) is quality expectation Q02, not a requirement, so that the default-output requirement (R06) fits in the limit of 12. | Fabien Meyer | Proposed by the Idea Shaper and flagged for review. Accepted with the approval of this revision. |
| 2026-11-28 | This revision of PRD-002 is approved. | Fabien Meyer | Explicit statement "I approve PRD-002" in the idea-shaping session. |
| 2026-11-28 | Add a requirement ID mapping from the earlier PRD to this revision. The mapping changes no requirement, priority, scope, or decision. | Fabien Meyer | Explicit request after approval, to support the re-trace of SPEC-002, ADR-005, and ADR-006. |

## Approval

Fabien Meyer approved this revision on 2026-11-28 with the explicit statement
"I approve PRD-002". The approval of 2026-11-27 and the freeze of 2026-11-28
applied to the earlier, larger PRD and are historical.

This PRD is approved, not frozen. Approval does not authorize implementation.

**Final product-package approval, 2026-11-29.** Fabien Meyer gave final
approval to the complete product package with the explicit statement "I give
final approval to the PRD-002 product package". The package is this PRD,
`docs/specifications/approved/SPEC-003-shared-logging-core.md` (version 3), and
`docs/decisions/assessments/SPEC-003-assessment.md` (version 3). The approval
followed the third product review of 2026-11-29, which returned `pass` with no
blocking finding. The approval does not authorize implementation. The next
stage is `/04-delivery-planning-issue-shaper` with the three package paths.

The requirement IDs of this revision are new. `PRD-002-R01` to `PRD-002-R12`
do not have the meaning of the same IDs in the earlier PRD. SPEC-002, ADR-005,
and ADR-006 were written against the earlier PRD. They must be traced again to
this revision before they are used as evidence for it. Use the requirement ID
mapping in the Size assessment section.

## Related documents

- `docs/product/vision.md`
- `docs/product/principles.md`
- `packages/elims-utils/docs/product/vision.md`
- `packages/elims-utils/docs/architecture.md`
- `backend/app/logging.py`
- `docs/product/requirements/superseded/PRD-001-database-crud.md`

```yaml
context-report:
  input-files: 3
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 29780
  estimated-output-tokens: 7445
  exact-context-used: unavailable
```
