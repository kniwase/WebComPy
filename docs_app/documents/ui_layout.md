---
title: Layout Components
description: AppShell, Sidebar, Container, Grid, Stack, SplitPane, and Card layout primitives with token-based responsive schemes.
---

# Layout Components

Layout components from `webcompy.ui` arrange application regions and page content with token-based spacing that adapts to light and dark themes. Every component ships as a headless/themed pair following the two-layer model in [UI Primitives](/documents/ui/primitives).

## At a glance

```python
from webcompy.elements import slot, span
from webcompy.ui import AppShell, Grid

AppShell()[
    slot("header", lambda: span["Application header"]),
    slot("main", lambda: span["Main content"]),
]
Grid(columns=3, gap="var(--space-4)")[span["Cell"]]
```

## Component overview

| Component | Purpose | Key props / slots | Headless / Themed |
|---|---|---|---|
| `AppShell` | Application grid with header, sidebar, and main regions | Slots: `header`, `sidebar`, `main`; region class hooks `cls_header`, `cls_sidebar`, `cls_main` | `webcompy.ui.headless.AppShell` / `webcompy.ui.AppShell` |
| `Sidebar` | Collapsible navigation region with a built-in toggle | `collapsed`, `on_toggle`, `drawer_mode`, `aria_label`; slots: `toggle`, `default` | `webcompy.ui.headless.Sidebar` / `webcompy.ui.Sidebar` |
| `Container` | Content constrained to a size preset | `size` (`sm`\|`md`\|`lg`\|`xl`\|`full`), slot: `default` | `webcompy.ui.headless.Container` / `webcompy.ui.Container` |
| `Grid` | Column-based child layout | `columns`, `gap`, slot: `default` | `webcompy.ui.headless.Grid` / `webcompy.ui.Grid` |
| `Stack` | One-dimensional flex layout along a single axis | `direction` (`vertical`\|`horizontal`), `gap`, `align`, `justify`, slot: `default` | `webcompy.ui.headless.Stack` / `webcompy.ui.Stack` |
| `SplitPane` | Resizable two-pane container with a separator handle | `orientation`, `ratio`, `min_ratio`, `max_ratio`, `step`, `on_change`; slots: `first`, `second` | `webcompy.ui.headless.SplitPane` / `webcompy.ui.SplitPane` |
| `Card` | Structural container with optional header/body/footer regions | Slots: `header`, `default`, `footer` | `webcompy.ui.headless.Card` / `webcompy.ui.Card` |

## AppShell and Sidebar

`AppShell` arranges up to three semantic regions in a CSS grid and emits a region wrapper only for each slot you supply, so absent regions reflow instead of leaving empty boxes. `Sidebar` owns a toggle button with `aria-expanded` and `aria-controls`; its `collapsed` prop accepts a signal written through on toggle, a plain value driven by `on_toggle`, or omission for uncontrolled internal state. In `drawer_mode` it also closes on Escape and restores focus to the toggle.

## Container, Grid, and Stack

`Container` caps content width at a named size preset (`sm`, `md`, `lg`, `xl`, or `full`) and centers it with token-based inline padding. `Grid` exposes `columns` and `gap` through `data-*` attributes and the `--wc-grid-columns` / `--wc-grid-gap` custom properties consumed by the layout stylesheet. `Stack` arranges children vertically or horizontally and forwards `gap`, `align`, and `justify` the same way. All three accept plain values, so drive preset changes from a signal by re-rendering the component inside `with reactive_view:` branches keyed on the signal value.

## SplitPane

`SplitPane` splits its `first` and `second` panes along a `role="separator"` handle that supports pointer dragging and keyboard adjustment (arrow keys step by `step`, Home/End jump to the bounds). Pass a signal as `ratio` or listen with `on_change`, and clamp the split with `min_ratio` / `max_ratio` between 0 and 1.

## Card

`Card` is a structural surface whose `header`, `default`, and `footer` regions render only when the matching slot is supplied, making it suitable for grouped summaries and preview frames.

## Live example

Use the switchers below to change the `Container` size, `Grid` columns and gap, and `Stack` direction and gap; drag or keyboard-adjust the `SplitPane` handle and watch the ratio readout; inspect a `Card` with header, body, and footer slots; and toggle the `Sidebar` inside a compact `AppShell` preview frame with header, sidebar, and main regions.

## Notes & caveats

- `Container` sizes are max-width presets, not fixed widths — on narrow viewports every preset simply fills the available space.
- `Grid` and `Stack` read `columns`, `direction`, and `gap` once at setup, so re-create them from `with reactive_view:` when those values need to change reactively.
- Keep `SplitPane` inside a container with a definite height (for example a token-sized frame) so both panes have a visible box in light and dark themes.
- The `AppShell` preview above is height-clipped to a compact frame; a real application shell fills the viewport by design.

## Next steps

- Review buttons, menus, avatars, chips, and typography primitives in [UI Primitives](/documents/ui/primitives).
- Arrange navigation regions and menus in [Navigation](/documents/ui/navigation).
- Inspect `data-state` contracts, `cls` / part-class hooks, and headless authoring patterns in [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
