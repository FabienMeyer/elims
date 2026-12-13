# Frontend quality

Apply this rule only when work changes a rendered user interface.

## Establish truth and direction

Read the product journey, the existing design system, tokens, components,
accessibility guidance, and representative current screens before editing.
Design around the user's primary job and real product material. Never invent a
metric, testimonial, customer, logo, capability, or successful form action.
Use an explicit placeholder when approved content or imagery is unavailable.

Preserve the established visual system unless an approved decision replaces
it. Use its tokens and components before adding styles or controls. A new
visual pattern needs a current user or product reason, not novelty alone.

## Quality tiers

### Floor: blocking

- Complete keyboard operation, visible focus, correct semantics, labels, and
  sufficient contrast.
- Reduced-motion behavior for nonessential animation.
- No clipped, overlapping, unreachable, or horizontally scrolling content at
  supported viewports.
- Loading, empty, error, success, disabled, and permission states required by
  the journey are understandable and operable.
- No invented facts, fake functionality, hidden failure, console error, broken
  request, or inaccessible primary action.

### Reflex: justify or correct

Challenge generic agent defaults such as nested cards, decorative icon tiles,
unnecessary gradients, excessive pills, weak hierarchy, repeated section
shapes, placeholder dashboards, and motion without meaning. They are allowed
when the existing design system or a recorded product reason supports them.

### Finish: non-blocking craft

Check spacing rhythm, alignment, type hierarchy, copy clarity, density,
consistent states, and restrained motion. Finish findings never block delivery
unless they expose a Floor defect or approved acceptance failure.

## Verify the rendered result

Run the existing frontend lint, tests, build, and Playwright checks. Inspect the
real rendered result in a browser at every project-supported viewport and at
least one narrow and one wide viewport when none are specified. Exercise
keyboard navigation, reduced motion, theme variants, and relevant state
transitions. Capture screenshots for material visual changes and compare them
with the intended journey and incumbent design, not with an imagined page.

## React accessibility patterns

These patterns make the Floor tier concrete for React components. A breach of
one of them is a Floor defect.

- Use the native element for the intent. An action is a `<button
  type="button">`; navigation is an `<a href>`. A `<div>` or `<span>` with
  `onClick` is a defect unless it also has a `role`, `tabIndex={0}`, and an
  Enter and Space key handler, and no native element fits.
- Every `<input>`, `<select>`, and `<textarea>` has a visible `<label>`
  connected through `htmlFor` and `id`. Generate ids with `useId()`. A
  placeholder is not a label.
- A field error is connected to its field with `aria-describedby`, and the
  field has `aria-invalid` while the error shows. A required field uses
  `required`; a visual asterisk alone conveys nothing.
- An icon-only button has an `aria-label`, and its icon has
  `aria-hidden="true"`. A decorative image has `alt=""`; a meaningful image
  has `alt` text that states its information.
- Heading levels do not skip, for example from `<h1>` to `<h4>`.
- A status that changes without navigation, such as a save result or a
  loading result from TanStack Query, is announced through `role="status"`
  (polite) or `role="alert"` (urgent errors only).
- A disclosure control sets `aria-expanded` and `aria-controls`.
- A dialog has `role="dialog"`, `aria-modal="true"`, and `aria-labelledby`.
  It moves focus inside when it opens, keeps Tab inside while open, closes on
  Escape, and returns focus to the control that opened it. Prefer the native
  `<dialog>` element with `showModal()`, which gives most of this behavior.
- Animation that is not essential stops under
  `prefers-reduced-motion: reduce`, preferably in CSS through a media query.
- Use ARIA only when native semantics are not sufficient. Do not put
  `aria-label` on an element without a role, `aria-hidden` on a focusable
  element, or a positive `tabIndex` on any element.

Prefer Testing Library queries by role and accessible name, such as
`getByRole("button", { name: "Save" })`, so that the tests also prove the
accessible name.

These patterns adapt the `frontend-a11y` skill of
[everything-claude-code](https://github.com/affaan-m/everything-claude-code)
(MIT License, Copyright (c) 2026 Affaan Mustafa), at commit `4adeee6`.
