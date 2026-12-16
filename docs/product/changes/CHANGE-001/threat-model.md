# CHANGE-001 threat model

This threat model supports SPEC-001 and ADR-001, shared logging rules for ELIMS
components. The `critical` workflow profile requires it.

- **Date:** 2026-12-07
- **Owner:** Fabien Meyer
- **State:** proposed. The approval of ADR-001 confirms it, and the security
  review examines it.

## Scope

Included: the log output of the backend, the migrations, and the CLI; the
`X-Correlation-ID` header; the logging check and its path to the merge gate.

Excluded: frontend log events, log collectors, and the logs of MariaDB, Nginx,
Traefik, Grafana, and Prometheus. This delivery does not change them.

## Assets

| Asset | Why it is important |
| --- | --- |
| Credentials | A credential in a log event gives access to ELIMS or its services. |
| Personal data | PRD-001 forbids it in log events in all environments. |
| Log events | Developers and operators use them to find faults. They must be complete and correct. |
| Merge gate and CI output | The logging check protects `main`. The repository is public, so each person can read the CI output. |
| Availability of the backend | A logging fault must not stop the backend after it starts. |

## Trust boundaries

1. **Client to backend.** A client controls the request, the `X-Correlation-ID`
   header included. The backend does not trust it.
2. **Library to host pipeline.** A library controls the text of its records. The
   host pipeline does not trust the text of errors in production.
3. **Process to log storage.** Operators and log consumers can read all that a
   process writes to standard output and standard error.
4. **Contributor to `main`.** A pull request can change code, and it can change
   the logging check. CI runs the version of the check that is in the pull
   request.
5. **CI to the public.** The output of the logging check crosses this boundary.

## Threats

| ID | Threat | Control | Evidence | Remaining risk |
| --- | --- | --- | --- | --- |
| T-01 | ELIMS code writes a credential or personal data in a log event. | Rules LR-07 to LR-11d. The logging check blocks the pull request (ADR-001 D3, D6). | AC-07 to AC-12, AC-24 | Low for tested code. See T-07. |
| T-02 | A library record contains forbidden data. | Production removes the text of library errors. The uvicorn access log and WebSocket support are off. SQLAlchemy stays at `warning`. The check examines library records in tests. | AC-18, AC-25, AC-35; ADR-001 D2 and D7 tests | Low. Text at `info` and `warning` stays in the event. |
| T-03 | A process that fails writes an exception message with a secret. | ELIMS entry points and the failure handler (ADR-001 D7). Only the names of invalid settings are written. | AC-35 to AC-38 | Low |
| T-04 | A running process writes plain text that does not go through the host pipeline. | None at run time. See [Accepted risk](#accepted-risk-t-04). | AC-18 examines a sample of production output. | **Accepted by the owner** |
| T-05 | A client sends text in `X-Correlation-ID` to write false log events, or to put data in log events (injection). | Only a version 4 UUID is valid. An invalid value is never written. JSON rendering escapes each value. | AC-16, AC-32 | Low |
| T-06 | A client uses the correlation identifier of another action, so that a developer reads wrong events together. | The identifier gives no access and is not audit evidence. | Security review | Low. The identifier helps diagnosis only. |
| T-07 | The team trusts the logging check too much. The check misses a person name in free text, an unknown pattern, or code without tests. | Reference sets, code review, and security review. | AC-07, AC-24 | **Accepted by the owner on 2026-12-06** (SPEC-001, Assumption lifecycle) |
| T-08 | A pull request makes the check weaker: it changes the rule catalogue, adds a test-only library, adds a marker, or breaks the capture. | Markers cannot suppress blocking rules. Guard tests protect the list of test-only libraries. Capture integrity is verified after each test. Code review examines each change to the check. | AC-23, AC-26; ADR-001 D3 tests | **Medium.** GitHub requires no approving review, so the review is a process control. |
| T-09 | A pull request is merged although the check failed. | The `main` ruleset requires `ci-ok`. | AC-20, AC-33 | Low after the owner changes the ruleset. **High before that.** |
| T-10 | The output of the logging check shows the forbidden value in public CI output. | A finding contains the rule and the location, and never the value (QE-03). Tests use synthetic values only. | AC-21 | Low |
| T-11 | A client sends many requests to flood the log. The log rotation then deletes earlier events. | Each container keeps at most three files of 10 MB, so the disk does not fill. Events have a small size and contain no received header. A request with an invalid header adds one event at most. | AC-16; Compose configuration | **Medium.** There is no rate limit and no log collector. The risk exists today, and this delivery adds at most one event for each request. |
| T-12 | A logging fault stops the backend. | The pipeline stops the process only at startup. A deployment can return to the earlier image and Compose file. | ADR-001 failure-containment test; AC-31 | Low |
| T-13 | Development output contains a secret, and a developer copies it to a public issue. | Credentials and personal data stay forbidden in log events. The home folder path becomes `~`. | AC-39 | Low. A Python traceback in development is not restricted. |
| T-14 | A wrong `ENVIRONMENT` value turns off the production rules. | A missing or unknown value has the same effect as `production`. `compose.production.yml` sets the variable, which has priority over a `.env` file. | AC-35, AC-38 | Low |
| T-15 | The release token (`RELEASE_PLEASE_TOKEN`) is stolen. The merge gate makes it necessary. | The owner creates a fine-grained token for this repository only and stores it as an Actions secret. | Owner step in SPEC-001, Dependencies | Low. The token can write contents, issues, and pull requests. |

## Accepted risk: T-04

| Item | Content |
| --- | --- |
| Risk | Python can print plain text to standard error while a process continues. The text can contain a secret. Known cases: an incorrect log call prints its arguments; an exception in a thread or in object cleanup prints its message; a Python warning prints its text. |
| Decision | Accepted by Fabien Meyer on 2026-12-07, until the sibling PRD "Safe, structured production logs" adds a control. |
| Scope | The backend and the CLI in `production`, while the process continues. ADR-001 D7 covers a process that stops. |
| Reasons | pytest fails a test that runs an incorrect log call (verified on 2026-12-07). ELIMS code starts no threads, has no cleanup methods, and emits no Python warnings. Production business routes are closed. |
| Detection | AC-18 fails when a line of the production sample is not JSON. |
| Reassess | When the first of these conditions occurs: production business routes are about to open, ELIMS code starts a thread, or a plain-text line is found in production output. |
| Consequence | A secret or personal data can reach the container log. The operator must then replace the secret and delete the log. |

## Conditions for later work

1. **Before production business routes open:** add a control for T-04, and decide
   if T-11 needs a rate limit or a log collector.
2. **Frontend diagnostics:** that change needs its own threats for log events
   that come from a browser.
3. **Authentication:** the first delivery with user identity must examine T-01
   and T-06 again.

## Result

No threat blocks this delivery. T-04 and T-07 are accepted risks. T-08 and T-11
stay at medium. T-09 needs the ruleset change of the owner before human
acceptance. The security review must confirm this result against the
implementation.

Language: STE-assisted. ASD-STE100 compliance is not formally verified.

```yaml
context-report:
  input-files: 8
  input-bytes: unavailable
  estimated-input-tokens: unavailable
  output-bytes: 7924
  estimated-output-tokens: 1981
  exact-context-used: unavailable
```
