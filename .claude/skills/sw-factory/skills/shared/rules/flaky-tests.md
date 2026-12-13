# Flaky tests

A test that fails at random must not start a correction loop or revert good
work.

## In a session

1. When a test fails and the failure is not explained by the current change,
   rerun only that test once, unchanged.
2. When the rerun passes, the test is flaky. Do not change production code for
   it and do not count a correction round. Record it as a follow-up with type
   `maintenance`, the test identifier, both outputs, and the suspected cause
   (timing, order, shared state, network, clock, or randomness), and add an
   observation with a `flaky-` pattern key (see `review-convergence.md`).
3. When the rerun fails again, treat it as a real failure.
4. Never mark a required test as skipped, retried in a loop, or expected to fail
   to make a gate pass. Quarantine is a human decision in the follow-up.

## On main

The `ELIMS main guard` workflow reruns the failed CI jobs on main once. A
failure that passes on the rerun opens a `follow-up` issue that names the jobs;
a failure that repeats reverts an automatic merge.

## Fixing a flaky test

Prefer removing the cause: a fixed clock, a seeded random generator, an
isolated temporary directory, an explicit wait on a condition instead of a
sleep, or a fake instead of the network. Record the cause as a lesson when the
same pattern repeats.
