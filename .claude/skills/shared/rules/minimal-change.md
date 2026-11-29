# Minimal complete change

Use this rule when implementation, refactoring, or review requires a design
choice. Approved behavior, accepted architecture, safety, and verification are
the floor; minimalism cannot override them.

## Map the impact first

Before proposing or changing production code, inspect the code path and record
the relevant:

- callers, consumers, and public exports;
- tests, fixtures, and test helpers;
- configuration, migrations, documentation, and operational resources;
- trust boundaries, sensitive data, destructive effects, compatibility, and
  failure paths.

Search by changed symbol and interface, not only by filename. The impact map is
the boundary of the change, not permission to add adjacent features.

## Choose the smallest complete solution

Evaluate viable solutions in this order:

1. Remove or avoid work that approved behavior does not require.
2. Reuse an established repository component or pattern.
3. Use a language, framework, browser, database, or operating-system feature
   already available to the project.
4. Use an installed dependency through its existing project integration.
5. Write the least new direct code that remains clear and testable.

Add a dependency, abstraction, layer, configuration option, wrapper, or
extension point only when current approved behavior, accepted architecture,
demonstrated reuse, testability, or measured risk justifies it. Do not trade
readability for fewer lines.

## Keep the solution complete

Update every affected caller, test, fixture, export, configuration item,
migration, and document required by the impact map. Preserve validation, error
handling, security, privacy, accessibility, data integrity, hardware safety,
and rollback or recovery behavior.

Prefer one focused test for each new material branch, loop, parser, concurrency
rule, security boundary, destructive action, or other risky behavior. Existing
approved acceptance criteria and the ELIMS TDD workflow remain authoritative
when they require broader evidence.

Report deliberately deferred work only when it is genuinely out of scope. Name
unchecked areas and residual risks; do not create speculative TODOs or comments.
