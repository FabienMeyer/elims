# Observability

The local stack includes Prometheus for metrics collection and Grafana for visualization.

## Start the stack

Copy `.env.example` to `.env`, replace `GRAFANA_ADMIN_PASSWORD`, and start the services:

```bash
docker compose up --build
```

- Grafana: <http://localhost:3000>
- Prometheus: <http://localhost:9090>
- Backend metrics: <http://localhost:8000/metrics>

Grafana automatically provisions the Prometheus data source and the **ELIMS backend overview** dashboard. Configuration is stored under `config/`; metric and dashboard data are stored in named Docker volumes.

With the Traefik overlay, Grafana is available through the host configured by `GRAFANA_DOMAIN`, which defaults to `grafana.localhost`.

## Production considerations

- Replace the default Grafana password before deployment.
- Do not expose Prometheus publicly unless access is authenticated and restricted.
- Protect Grafana with TLS and an identity provider or another suitable authentication layer.
- Adjust `PROMETHEUS_RETENTION` according to available storage and operational requirements.

## Delivery agent records

Read `sessions` in the derived run manifest or the chapter metrics in the
delivery comment. Each session with a final result reports the number of
`permission_denials` and the number of `system/api_retry` events as
`api_retries`. These are additive schema 2 fields. Older manifests replay
with an empty session list. Missing historical counts mean unknown.

Within each session, follow `parent` to an agent's `id`. The orchestrator
uses `root` and a null parent. Agent and Task calls use their tool IDs and
subagent type as the skill. A missing ID falls back to the event and block
positions. The last observed assistant model takes precedence over a requested
model. Missing models are `unknown`.

- `start` and `end` use stream timestamps. An `event:N` value gives the
  one-based order among parsed events when timing is unavailable. Do not
  calculate elapsed time from these positions.
- `status` is `completed`, `failed`, or `incomplete`. An unmatched call has
  a null end. The session result describes the root only.
- `evidence_hashes` contains SHA-256 digests of the redacted tool call and
  matching result blocks, or the final result event for the root. Recompute
  each from UTF-8 encoded Python JSON with sorted keys, ASCII escaping and
  compact separators. The records omit prompts and response bodies.
  These hashes support comparison and do not grant approval.

## Weekly delivery paths

In the weekly factory report, read **Recorded delivery paths** for each
issue and GitHub run. The report joins publication comments in finish order
within the reporting window. Local records and records without numeric IDs
stay separate. Repeated chapter sessions remain visible.

- **Critical path** lists the sequential chapters observed in that run.
  Session time sums their recorded seconds. It excludes queue time, gaps
  between jobs and human waiting time. Parallel agents run inside a chapter
  and their durations are not added again.
- **Time per chapter** shows each session separately. **Correction loops**
  uses the observed reviewer count after the initial review when available,
  including zero, then falls back to the declared rounds.
- **Human interventions** lists explicit human acceptance, rejection or
  blocking outcomes by chapter. A requested decision or pending acceptance
  is a handoff. Neither confirms that a person acted. Decisions made outside
  the metrics stream can be absent.

Unknown values are missing observations. Partial totals cover only the
reported sessions with a value. The report never reconstructs work outside
the selected window.
