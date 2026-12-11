---
issue: 0
candidate_commit: HEAD_SHA
board: name and revision
serial: board serial number
executor: human identity
executed_at: YYYY-MM-DDTHH:MM:SSZ
outcome: pending
---

# Bench acceptance: BOARD rev REVISION

The human fills this record at the bench. The agent prepares it from the
approved acceptance scenarios and the design limits, and never fills a measured
value. Store it as `docs/product/traceability/ISSUE-<n>-bench.md` and reference
it as the evidence of each hardware scenario in the human-acceptance receipt.

## Unit under test

| Item | Value |
| --- | --- |
| Board and revision | |
| Serial number | |
| Assembly (house, date) | |
| Fabrication files (commit) | |
| Firmware or configuration | |

## Equipment

Use calibrated equipment for every measured limit.

| Instrument | Model | Serial | Calibration due | Used for |
| --- | --- | --- | --- | --- |
| Bench supply | | | | |
| Multimeter | | | | |
| Oscilloscope | | | | |

## Environment and safety

- Ambient temperature:
- Supply voltage and current limit used for the first power-up:
- Safety precautions (isolation, ESD, eye protection, fusing):
- Stop condition: any reading outside its limit, smoke, smell, or heat. Remove
  power and record a defect.

## Visual inspection

| Check | Result | Note |
| --- | --- | --- |
| Solder bridges, missing or rotated parts | | |
| Polarity of diodes, capacitors, connectors | | |
| Connector pin 1 and keying | | |
| Damage, contamination | | |

## Power-up and rails

Power up with the current limit above. Record each rail before any functional
test.

| Net | Expected | Tolerance | Measured | Pass |
| --- | --- | --- | --- | --- |
| | | | | |

Idle supply current: expected `EXPECTED`, measured `MEASURED`.

## Functional scenarios

One row per approved hardware acceptance scenario.

| Scenario | Procedure | Expected | Observed | Pass | Evidence (photo, capture, log) |
| --- | --- | --- | --- | --- | --- |
| H01 | | | | | |

## Thermal check

| Component | Limit | Measured after `N` min | Pass |
| --- | --- | --- | --- |
| | | | |

## Defects and deviations

Each defect: what, where, measured value, impact, and whether it blocks
acceptance. A defect that does not block becomes a follow-up issue.

## Result

- Outcome: human-accepted / human-rejected
- Limitations:
- Signature (executor, date):
