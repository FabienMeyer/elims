# Assumption lifecycle

Do not let an uncertain external fact silently become a requirement, decision,
or implementation premise.

Use `[UNVERIFIED]` when relevant factual evidence is unavailable. Record:

- the claim and why it matters;
- its owner;
- the evidence or experiment that will verify it;
- the latest workflow gate by which it must be resolved;
- the consequence if it is false.

Use `[ACCEPTED-RISK]` only after an explicit human decision to proceed without
verification. Record the decision maker and date, bounded scope, consequence,
mitigation, and the event or date that requires reassessment.

An unresolved `[UNVERIFIED]` item blocks approval when it can change product
scope, observable behavior, architecture, security, privacy, data integrity,
safety, migration, or acceptance evidence. Other items may continue only when
their resolution gate is later and the current artifact states that gate.

Neither tag substitutes for evidence. Resolve a verified item by replacing the
tag with the evidence and updating every downstream reference. Preserve an
accepted risk until its reassessment condition is satisfied or a human closes
it explicitly.
