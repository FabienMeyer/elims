---
id: ADR-006
title: Log store, collector, and frontend log format in the development stack
status: accepted
date: 2026-11-28
decision_makers: [Fabien Meyer]
related_prd: PRD-002
related_specifications: [SPEC-002]
language_standard: ASD-STE100 Issue 9
ste_status: not-formally-verified
---

## Context

SPEC-002 requires that backend and frontend container log events are searchable in Grafana in the development Docker stack, with no manual step (G01 to G11, FC01 to FC07). Only signed-in users may see them (G08). The log store keeps events 15 days (G07).

Facts read on 2026-11-28:

- `compose.yml` has Prometheus and Grafana 13.2.1 in the `observability` profile. Grafana has one data source (Prometheus). No log store and no collector exist.
- Docker keeps each container output with the `json-file` driver (3 files of 10 MB).
- The frontend image is `nginx:1.31.9-alpine-slim`. It runs as user 101 with `access_log /dev/stdout` in the default format and `error_log /dev/stderr warn` (`frontend/nginx-main.conf`).
- Nginx does not let a user change the format of its error log. Its request-related error lines carry the client address and the request line with its query string.
- `frontend/nginx.conf` has `location / { try_files $uri $uri/ /index.html; }`. For each single-page-application route and for `/`, Nginx makes an internal redirect to `/index.html`. After that redirect, the variable `$uri` is `/index.html`. The variable `$request_uri` is not changed by an internal redirect, and it holds the query string.
- A request for a path that does not exist returns the status 200 with the application shell, except under `/assets/`, where `try_files $uri =404` returns 404.
- The same frontend image runs in production (`compose.production.yml`).
- No Docker daemon runs and no Nginx is installed on the host where this ADR was revised. No Nginx rule in this ADR was run.
- Compose reads every variable of the file when it parses it, also for services in profiles that are not active.

This ADR decides AQ9, AQ10, and AQ14 of SPEC-002.

## Decision drivers and constraints

- No manual setup after the start of the profile (G01).
- Nothing in this stack is reachable from the host except Grafana (G08).
- The query string and the client address must not reach any output (PRD-002 R41, R42; SPEC-002 FC03).
- The path of a frontend event is limited to two segments, and the collector masks the pattern parts in it (SPEC-002 FC06, G09).
- Nginx writes the frontend events with millisecond precision (SPEC-002 FC07).
- The stack runs on developer machines, including Docker Desktop on Windows.
- The existing Prometheus data source and dashboard must stay (G03).
- The stored line keeps its form. The collector replaces the parts in P04a to P04d in frontend lines (G09). It attaches the service name, `level`, and `component` to the line as Loki labels. Labels are index data. They are not part of the stored line (see decision 2).
- The service that gives the collector access to Docker must allow read calls only (G11).

## Considered alternatives

| Alternative | Benefits | Costs and risks | Reversibility |
| --- | --- | --- | --- |
| S1. Grafana Loki (owner choice). | Same vendor as Grafana. Native data source. Light in single-binary mode. | A new service and a new query language (LogQL). | High. The stack is for development only. |
| S2. VictoriaLogs. | Light. | Needs a Grafana plugin and a separate collector. | High. |
| S3. OpenSearch. | Strong search. | Heavy for a development stack. More setup for Grafana. | High. |
| K1. Grafana Alloy (owner choice). | Replaces Promtail, which Grafana has announced as end of life. Finds Docker containers and can change lines before storage. | A new service with its own configuration language. | High. |
| K2. Promtail. | Known. | End of life announced by Grafana. | High, but a dead end. |
| K3. Docker Loki logging driver. | No collector service. | The operator installs a plugin on the host, which breaks "no manual step". | Medium. |
| P1. A Docker socket proxy between the collector and Docker (owner choice). | Alloy never holds the real socket. The proxy allows only read calls. | One more service and image in the profile. | High. |
| P2. Mount the Docker socket in the collector. | Simplest. | A read-only mount does not make the Docker API read-only. The collector could control containers. | High. |
| P3. Read the container log files on the host. | No socket. | The host path differs on Docker Desktop for Windows. | Medium. |
| N1. Switch off the Nginx error log (owner choice). | Nothing sensitive can leave through it. | Non-request Nginx messages are lost, for example errors at start-up. | High. |
| N2. Mask error lines in the collector. | Keeps all messages. | The raw lines stay in the Docker log. The masking rules exist twice. | High. |
| N3. Filter the error log inside the container. | Meets FC04 as written. | A custom entrypoint, signal handling, and a change to the frontend image. | Medium. |
| PA1. Keep two path segments in Nginx, and mask the pattern parts in Alloy (owner choice). | Nothing deeper than two segments is stored. A simple `map` rule. | An identifier or a name in the first two segments is stored. The detail of longer paths is lost. | High. |
| PA2. Replace identifier-like segments in Nginx. | More detail stays. | It is a guess. Names and asset tags can pass. | High. |
| PA3. Mask the pattern parts in Alloy only. | The full path stays. | Only email-shaped values are masked. | High. |
| T1. Millisecond precision for frontend events (owner choice). | Possible with stock Nginx variables and `map` rules. | The timestamp has less precision than backend events. | High. |
| T2. Exact microsecond timestamps. | Same precision as backend events. | Stock Nginx cannot write them. It needs a log module or a filter in the image. | Medium. |

## Decision

The owner chose S1, K1, P1, N1, PA1, and T1. The other decisions are proposals that the owner reviews with this ADR.

1. **Log store (S1, owner choice).** Grafana Loki runs in single-binary mode in the `observability` profile. It uses a named volume and a file system store. It has no host port. Its configuration is in `config/loki/`. A compactor retention of 360 hours (15 days) deletes old events (G07). The implementation proves the limit of 16 days with AC66. Grafana Loki versions are chosen and pinned at implementation.
2. **Collector (K1, owner choice).** Grafana Alloy runs in the same profile. It has no host port. It collects only the services `backend`, `migrate`, and `frontend` (G04). Its configuration is in `config/alloy/`. It stores the line without change, except for the replacements in decision 4. It attaches three Loki labels to the line: the service name, `level`, and `component`. It reads `level` and `component` from the JSON line, because they have few values. The labels are index data. The stored line does not get a new field. `request_id` stays in the line and is found with a query (G06). The version is chosen and pinned at implementation.
    - **Read position (F09, AC69).** Alloy keeps the position of what it has read in its storage path. If this path is inside the container, a recreated container loses the position and misses the events of the stop period. Alloy therefore gets a named volume for its storage path, in the same way as Loki. A restart or a recreate then continues from the saved position. Docker must still hold the events (3 files of 10 MB for each container). This behavior of Alloy comes from its documentation and was not run. AC69 proves it with a stop and a start, and with a recreate of the container.
3. **Docker access (P1, owner choice).** A Docker socket proxy runs in the profile with no host port. It allows only the read calls that Alloy needs to find containers and to read their output. It refuses each call that creates, changes, or deletes a container, an image, a network, or a volume (G11, AC83). Alloy reaches Docker through the proxy and never mounts the socket. The image and its version are chosen at implementation. The implementation must confirm that the image is maintained and must pin it.
4. **Masking in the collector (proposal).** Alloy replaces the parts in SPEC-002 P04a to P04d before it stores a line. It does this in each line of the `frontend` service, JSON or not (G09, AC78). It also does this in each line of any collected service that does not start with `{`, gives that line the label `level` equal to `unknown`, and uses the service name as component (G10). The patterns are written in the Alloy configuration and in `elims-utils`. Both implementations must pass one shared set of test values, so that they do not drift (AC70, AC78).
    - **Encoded email address (P04a, OQ26).** In lines of the `frontend` service only, the Alloy email pattern also matches an address in which `@` is written as `%40`. The Python pattern in `elims-utils` does not change, because P04a limits the `%40` form to frontend lines. The shared test values hold the `%40` case for Alloy only. Alloy uses the RE2 regular expression engine, which gives run time that is linear in the text length. This property comes from the Alloy documentation and was not run.
    - **Labels (G09, OQ26).** The labels of decision 2 are index data and are not part of the stored line. This matches G09 as approved in version 4.
5. **Grafana (proposal).** A provisioned Loki data source is added in `config/grafana/provisioning/datasources/`. The Prometheus data source and the dashboard stay (G03). Grafana depends on Loki. No Loki or Alloy port is published (G08).
6. **Frontend access events (PA1 and T1, owner choices; the mechanism is a proposal).** Nginx writes one JSON line for each request with its own `log_format` and `escape=json`. The line has the keys of SPEC-002 FC01 and no client address, user agent, referrer, cookie, or authorization header (FC03). The rules below go in `frontend/nginx.conf`. The `access_log` line of `frontend/nginx-main.conf` is removed, because `conf.d` is included at the end of that file and Nginx must read a `log_format` before it is used. A regular expression that contains braces must be in double quotes. The rules and the facts that they rely on follow the list, in the section "Nginx rules for decision 6".
7. **Frontend error log (N1, owner choice).** The Nginx error log is switched off in the frontend container: `error_log /dev/null`. Failed requests stay visible as access events with the status 5xx. Nginx can still write a few lines to standard error before it reads its configuration. This is a known limit.

### Nginx rules for decision 6

```nginx
# Path (FC06). $request_uri is the original request and try_files does not change it.
# $uri is not used: it is /index.html after the try_files redirect.
# The query string is cut by [^?]. A path with more than two segments is cut to two plus /*.
map $request_uri $log_path {
  ~^(?<lp1>/[^/?]*/[^/?]*)/[^?]+  "$lp1/*";
  ~^(?<lp2>/[^?]*)                $lp2;
  default                         "";
}

# Level (FC05).
map $status $log_level {
  ~^5     error;
  ~^4     warning;
  default info;
}

# duration_ms (FC07). $request_time is seconds with three decimals, for example 0.005 or 1.234.
# The first rule removes the leading zeros of 0.0xx. The second joins seconds and decimals.
# All other values (0.000) give 0, which is a valid JSON number.
map $request_time $log_duration_ms {
  "~^0\.0*(?<ld1>[1-9][0-9]*)$"                $ld1;
  "~^(?<ld2>[1-9][0-9]*)\.(?<ld3>[0-9]{3})$"  "$ld2$ld3";
  default                                      0;
}

# timestamp (FC07). One map reads $time_iso8601 and $msec together, so that the two parts
# come from one evaluation. It accepts the offset +00:00 only and writes the form of E02.
# With another offset, the value is the raw $time_iso8601 and has no Z. AC56 then fails
# in a visible way, and no event gets a wrong time with a Z.
map "$time_iso8601|$msec" $log_timestamp {
  "~^(?<lt1>[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})\+00:00\|[0-9]+\.(?<lt2>[0-9]{3})$"  "$lt1.${lt2}000Z";
  default                                                                                                $time_iso8601;
}

# request_id (FC02). A JSON key cannot be left out by a variable, because escape=json
# would escape the quotes. Two formats and two conditional access_log lines are used.
map $upstream_http_x_request_id $log_with_rid    { ""  0; default 1; }
map $upstream_http_x_request_id $log_without_rid { ""  1; default 0; }

log_format elims_json escape=json
  '{"timestamp":"$log_timestamp","level":"$log_level","event":"http_request","component":"frontend",'
  '"method":"$request_method","path":"$log_path","status":$status,"duration_ms":$log_duration_ms}';
log_format elims_json_rid escape=json
  '{"timestamp":"$log_timestamp","level":"$log_level","event":"http_request","component":"frontend",'
  '"method":"$request_method","path":"$log_path","status":$status,"duration_ms":$log_duration_ms,'
  '"request_id":"$upstream_http_x_request_id"}';

access_log /dev/stdout elims_json_rid if=$log_with_rid;
access_log /dev/stdout elims_json     if=$log_without_rid;
```

The rules were designed from the Nginx documentation and were not run (see Context). What the rules rely on:

- `$request_uri` is the original request URI with its arguments, as the client sent it. An internal redirect does not change it. This is why it replaces `$uri`.
- `$request_uri` is not decoded. A path with `%40` instead of `@` is stored as sent. The Alloy email pattern of decision 4 matches the `%40` form (P04a, OQ26), so the stored `path` has the marker. Another encoding of `@` or of the whole segment is not matched. This is a residual risk (OQ19).
- `$request_time` always has three decimals, so the two `map` rules cover every value.
- `$time_iso8601` is local time with an offset, and `$msec` is the time in seconds with three decimals. The `map` accepts the offset `+00:00` only.
- The container time zone is UTC only if the image has no time zone and the compose file sets none. This is **not verified**. See the check in Verification. The rule does not depend on the answer: a container that is not in UTC gives a visible failure of AC56, not a wrong time.
- A request that Nginx refuses before it reads the request line has an empty `$request_uri`. Its `path` is empty. This is an accepted limit.

**Specification amendments.** Decision 7 conflicted with the first version of SPEC-002 FC04. The owner approved an amendment of SPEC-002 on 2026-11-28. FC04, F13, AC59, AC77, OQ13, and OQ18 now say that the frontend container writes no error log events. On the same day, the owner approved version 3 of SPEC-002, which adds G09 (masking of frontend lines), G11 (read-only Docker access), FC06 (the two-segment path), and FC07 (millisecond precision). This ADR follows the specification as approved in version 4.

**Specification version 4.** The check of this ADR against SPEC-002 version 3 found four points. The owner approved SPEC-002 version 4 on 2026-11-28 with the corrections below. This ADR follows them.

- **G09.** The collector does not change a stored line, except for the replacements of P04. It attaches the service name, `level`, and `component` as labels (decision 2).
- **AC77.** The second request is for `/assets/missing.js`, which returns 404 through `try_files $uri =404`. A path that does not exist elsewhere returns 200 with the application shell.
- **AC78.** The paths for the application fallback return 200 at level `info`. The test adds the path `/jane.doe%40example.org/profile`.
- **P04a.** In frontend lines, the email pattern also matches the `%40` form (decision 4).

## Consequences

### Positive

- Backend and frontend events are searchable in Grafana in one stack, with no manual step.
- The Docker control surface is limited to read calls.
- The error log of Nginx cannot leak the query string or the client address.
- Nothing changes in production for the stack. Production gets only the new Nginx format and no Nginx error log (SPEC-002 OQ24).

### Negative

- Four new services in the profile: Loki, Alloy, the socket proxy, and the password guard (assessment for SPEC-002). The password guard is not decided here. The assessment decides it (AQ11).
- Two new named volumes: one for Loki and one for the storage path of Alloy.
- A new query language and two new configuration files for developers to learn.
- Nginx start-up and non-request errors are not in the container output.
- Patterns for masking exist in Python and in Alloy.
- The `path` of a frontend event keeps up to two segments. An identifier or a name in them is stored in Grafana, and only the pattern parts are masked there (SPEC-002 OQ19).
- The Docker log of the frontend container is not masked by the collector. It can hold an email address in the first two path segments until Docker removes it.
- The Nginx format uses `map` rules that are harder to read than a plain format.

### Risks

- The stack needs more memory and slows the start of the profile.
- The proxy image can lose maintenance. It is pinned, and the profile is for development only.
- The `map` rules for the timestamp, the duration, the level, and the path are not yet run in Nginx. AC56, AC58, and AC78 must prove them. If a rule cannot give the form of FC06 or FC07, the work returns to the specification step.
- The timestamp combines the date and time from `$time_iso8601` with the fraction from `$msec`. Both come from the time that Nginx caches for the request. This was not verified. At a change of second, the two parts could differ by one second. AC56 must compare the timestamp to the time of the request with a tolerance of one second.
- The container time zone is not verified as UTC. A container that is not in UTC gives a timestamp without `Z` and a failure of AC56 (decision 6).
- Alloy keeps its read position only if its storage path is a named volume. Without the volume, AC69 fails after a recreate.
- A proxy setting that is too wide would let the collector change containers. AC83 checks it.
- A change of the Loki or Alloy configuration language can break the files at a version change. The versions are pinned.
- Retention is by compactor. A wrong setting can keep events longer than 16 days. AC66 checks the setting.

## Migration and compatibility

- No data moves. No log data exists in a store today.
- `compose.yml` gets the new services in the `observability` profile and a volume for Loki. `compose.production.yml` does not change.
- `frontend/nginx-main.conf` (no `access_log` line, and `error_log /dev/null`) and `frontend/nginx.conf` (maps, formats, and `access_log` lines) change. The change applies to every environment that uses the frontend image, including production. Operators who read Nginx access lines in the old format must adapt.
- `config/grafana/provisioning/datasources/` gets one file. The existing files stay.
- `config/README.md` and the operations documentation must describe the new services and the password rule.

## Security and operations

- Only Grafana publishes a host port, on `127.0.0.1` (existing behavior). The Loki and Alloy services and the proxy publish none (SPEC-002 G08).
- Loki runs without sign-in. This is acceptable because it has no host port and only Grafana and Alloy reach it on the stack network.
- The proxy is the only service with the Docker socket. It allows read calls only and refuses every other call (G11, AC83).
- The stack never stores raw Nginx error lines.
- The collector masks the pattern parts in frontend lines before it stores them (G09). The frontend path keeps at most two segments (FC06).
- No secret is added. `GRAFANA_ADMIN_PASSWORD` stays an environment variable and must not appear in any output.
- Operators start the stack with the `observability` profile. They see events in Grafana after the check in SPEC-002 AC60 and AC61.

## Verification

- SPEC-002 AC56 to AC70, AC77, AC78, and AC83 run against the development Docker stack.
- A check lists the published host ports (AC64).
- A check proves that the proxy refuses a call that changes a container (G11, AC83).
- A check sends frontend requests with an email address, an email address with `%40`, an identifier, and a deep path, and reads the stored `path` (FC06, G09, P04a, AC78). A second check sends a request for `/assets/missing.js` and a request with a body of 2 MiB, and reads the statuses 404 and 413 at level `warning` (AC77).
- A check reads the labels of a stored line and shows that the stored line itself has no added field (G09).
- **Before implementation**, a person with a running Docker daemon runs the checks below. The result goes into the issue for the Nginx change.
  - `docker run --rm nginx:1.31.9-alpine-slim date +%z` prints `+0000` when the image runs in UTC.
  - `nginx -t` in the same image, with the new `nginx-main.conf` and `nginx.conf` mounted at their normal paths, shows that the rules are valid.
  - Requests to the container for `/`, `/?q=x`, `/a/b`, `/a/b/c?x=1`, `/api/users/42/orders`, and `/assets/missing.js` show the lines in the form of FC01, with the paths `/`, `/`, `/a/b`, `/a/b/*`, `/api/users/*`, and `/assets/missing.js`, the statuses, and the levels.
- AC69 runs with a stop and a start of the collector, and with a recreate of its container.
- A check reads the Loki retention setting (AC66). A 15-day wait is not part of the test.
- Shared test values prove that Python and Alloy patterns give the same result (AC70, AC78).
- The strict MkDocs builds pass after the documentation change.

## Approval

Accepted by Fabien Meyer on 2026-11-28 (version 4, with the revisions below).

- **Version 1, 2026-11-28.** Fabien Meyer accepted it with the statement "I approve ADR-005, ADR-006 and the SPEC-002 assessment".
- **Version 2, 2026-11-28.** The ADR was revised to match SPEC-002 version 3 (masking of frontend lines, read-only Docker access, the two-segment path, the millisecond timestamp). Fabien Meyer accepted it with the statement "I approve ADR-006".
- **Version 3, 2026-11-28.** The ADR was revised after the product review. Decision 6 now takes the path from `$request_uri`, because `$uri` is `/index.html` after `try_files`. It gives the `map` rules for the path, the level, `duration_ms`, and the timestamp, and a way to leave `request_id` out. Decision 2 records the Alloy storage volume (F09, AC69) and states that labels are not part of the stored line. The ADR lists four corrections for SPEC-002 (G09, AC77, AC78, P04a). The language is neutral. This reopens the acceptance.
- **Version 4, 2026-11-28.** The ADR was updated for SPEC-002 version 4, which the owner approved. Decision 4 adds the `%40` pattern and the label rule. The risks and the verification list follow AC77, AC78, G09, and P04a. The list of pending specification points is replaced by a record of version 4. Fabien Meyer accepted this version with the statement "I approve ADR-005 and ADR-006".

The approval covers this ADR only. It does not authorize implementation.

## Related documents

- `docs/product/requirements/draft/PRD-002-shared-logging-wrapper.md`
- `docs/specifications/proposed/SPEC-002-shared-logging-capability.md`
- `docs/decisions/accepted/ADR-005-shared-logging-library-and-pipeline.md`
- `docs/decisions/assessments/SPEC-002-assessment.md`
- `compose.yml`
- `config/`
- `frontend/nginx-main.conf`
- `frontend/nginx.conf`

```yaml
context-report:
  input-files: 27
  input-bytes: 97315
  estimated-input-tokens: 24328
  output-bytes: 23519
  estimated-output-tokens: 5880
  exact-context-used: unavailable
```
