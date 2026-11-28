# Domain language

Use one term for each domain concept and one meaning for each term. During PRD
and specification shaping:

- identify terms that users, code, or existing documents use differently;
- test each definition with one normal scenario and one boundary or failure
  scenario;
- prefer the domain user's term unless it conflicts with an established ELIMS
  term or would be misleading;
- distinguish a business concept from its database model, API representation,
  UI label, and implementation class;
- record synonyms and deprecated terms instead of alternating between them.

Keep feature-local terms in the PRD and specification. Add a term to
`docs/product/glossary.md` only when two or more product capabilities use it.
A glossary entry records the preferred term, definition, synonyms, scope, and
source artifact. Create the file from
`../templates/domain-glossary-template.md` when the first shared term appears.
Do not create a glossary merely to rename familiar technical terms.
