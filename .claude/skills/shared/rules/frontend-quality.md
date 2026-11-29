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
