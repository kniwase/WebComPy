---
title: UI Primitives
description: Headless cores and token-themed skins for WebComPy UI primitives such as Spinner, Button, Avatar, and Chip.
---

# UI Primitives

WebComPy ships first-party UI components in two layers so that both "just make it work" and "I want full design control" profiles are served by the same components:

```text
webcompy.ui.headless.Spinner     behavior core  (state, ARIA, focus; no styling)
webcompy.ui.components.Spinner   themed skin    (token-based defaults)
webcompy.ui.Spinner              the themed variant (default import path)
```

The **headless layer** owns all behavior: state management, ARIA roles and attributes, keyboard interaction, and focus management. It emits no visual styles — only the structural CSS its behavior requires. The **themed layer** renders the corresponding headless component and adds default class names whose rules ship in the framework stylesheet and consume the design tokens. The themed layer carries zero behavior logic, so a behavior fix lands in exactly one place.

## At a glance

Import themed components directly from `webcompy.ui`, or import headless components from `webcompy.ui.headless` when you want full control over CSS:

```python
from webcompy.ui import Spinner
from webcompy.ui.headless import Spinner as HeadlessSpinner

Spinner(label="Loading data", size="sm")
HeadlessSpinner(label="Loading data", cls="my-spinner")
```

## Three import paths

```python
from webcompy.ui import Spinner           # themed (default, convenient path)
from webcompy.ui.components import Spinner  # themed (explicit)
from webcompy.ui.headless import Spinner    # headless (full control)
```

Importing a name from `webcompy.ui` always yields the themed variant. Use `webcompy.ui.headless` when you want to supply every visual decision yourself. Both namespaces expose the same component names, and the full 84-component themed showcase is documented live under [UI Components](/documents/ui/primitives) — see also [Layout Components](/documents/ui/layout), [Overlay Components](/documents/ui/overlay), and [Disclosure & Feedback](/documents/ui/disclosure).

## Stylesheet delivery and cascade

WebComPy serves the framework UI CSS as two bundled, content-hashed files (SHA-256[:8]) under `/_webcompy-ui/`:

- `/_webcompy-ui/index.<hash>.css` concatenates `tokens.css`, `reset.css`, `layout.css`, `components.css`, `primitives.css`, `code-block.css`, and `syntax-theme.css` in that order, with the fixed six-layer order `@layer reset, tokens, layout, components, prose, app;` at the top and zero `@import url()` directives.
- `/_webcompy-ui/prose.<hash>.css` is a separate bundle, enabled by default via `WebComPyAppConfig(use_prose_style=True)` (set `use_prose_style=False` to opt out — no manual head link needed).
- The unhashed logical bundle names and the individual source CSS files are no longer served or emitted and return 404. Hashed bundles emit `Cache-Control: public, max-age=31536000, immutable` in prod/prebuilt/SSG serving and `no-cache, must-revalidate` in dev mode; in `single_file=True` mode the index bundle (and the prose bundle, when enabled) is inlined instead of linked.
- Themed components assume the bundled `/_webcompy-ui/index.<hash>.css` stylesheet (included automatically when the framework CSS assets are loaded).
- Themed defaults live inside `@layer components`, so `webcompy.css` rules in `@layer app` (authored with `css()`, `css.raw()`, `StyleSheet`, `GlobalStyleSheet`, or `keyframes()`) and unlayered user CSS override them without specificity escalation. User CSS placed inside `@layer components` competes by source order — the framework stylesheets load first, so later rules win without `!important`.

## The headless contract

Headless components expose their interaction state on the DOM through `data-state` attributes with a documented per-component vocabulary. `Spinner` uses a single state:

```html
<div class="webcompy-headless-spinner" role="status" data-state="loading">
  <span class="webcompy-sr-only">Loading data</span>
</div>
```

Accessibility is built in: the `label` prop renders visually hidden text (the `webcompy-sr-only` structural style comes from the component itself), and `aria_label` is used as the `aria-label` attribute when `label` is omitted.

Styling hooks: every component accepts a `cls` prop (`ClassValue`: strings, signals, nested sequences, and conditional class mappings) applied to its root element, and user classes are appended after the framework classes so user rules win at equal specificity. Multi-part components expose part-specific props (`cls_panel`, `cls_trigger`, `cls_tab`, etc.). Legacy `class_name` / `class_*` props raise `TypeError`.

```python
from webcompy.ui.headless import Spinner

Spinner(label="Loading data", cls="my-spinner")
```

```css
.my-spinner[data-state="loading"] {
  /* your own visual language, driven by the state attribute */
}
```

## The themed layer

Themed components are thin compositions: they forward your `cls` (and every other prop) to the headless component and add default classes styled by rules inside the `@layer components` cascade of the bundled `/_webcompy-ui/index.<hash>.css`. The rules consume design tokens (`--color-*`, `--space-*`, ...), so themed components follow the light/dark theme automatically.

```python
from webcompy.ui import Spinner

Spinner(label="Loading data")              # medium (default)
Spinner(label="Loading data", size="lg")   # sm | md | lg
```

The themed `Spinner` draws a token-colored ring and animates it with a CSS rotation. When the user prefers reduced motion, the animation is suppressed and the static ring stays visible.

## Live example

The showcase below is rendered by the page component itself — the themed spinners are the real framework components, and the bottom row is the headless `Spinner` styled entirely by external CSS through `cls` and `data-state`. Below the spinners, the same showcase renders live `Button` variants (primary, secondary, ghost, danger, disabled, and loading), `IconButton` with an `aria_label`, a `ButtonGroup`, `LinkButton` (external and disabled), `CopyButton`, `DownloadButton` (text and bytes payloads), `MenuButton` with `MenuItem` entries that update a reactive readout, `ThemeSwitch` with a reactive theme readout, `Heading` levels 3 and 4, `Text` body/muted/caption variants, inline `Code`, `Kbd` shortcuts, `Avatar` initials at three sizes, `Chip` variants with a removable and a disabled chip, and horizontal and vertical `Divider` separators.

## Notes & caveats

- Headless components still attach structural behavioral CSS (such as `webcompy-sr-only` or positioning primitives), while leaving colors, borders, typography, and spacing unstyled.
- Pass props as keyword arguments and default or named slots via `[...]` and `slot("name", lambda: ...)` (using lazy callables for reopened overlays and panels) when calling UI components.
- `ThemeSwitch` updates the theme provided through dependency injection and raises `LookupError` when no theme manager is provided; read the current theme with `use_theme()` when you need a reactive readout.
- `MenuButton` validates its `items` as `MenuItem` mappings with a string `label` and a callable `on_select` per entry; keyboard-open the menu and select an item to see the callback fire once.
- `Chip` exposes its `variant` as a `data-variant` attribute and renders a remove button only when `removable` is set or `on_remove` is provided.

## Next steps

- Arrange pages with shells, containers, grids, stacks, split panes, and cards in [Layout Components](/documents/ui/layout).
- Explore modal, drawer, dropdown, toast, tooltip, and popover overlays in [Overlay Components](/documents/ui/overlay).
- Explore tabs, accordions, alerts, progress bars, badges, skeletons, cards, and feedback controls in [Disclosure & Feedback](/documents/ui/disclosure).
- See first-party form controls integrated with validation in [Forms](/documents/basic/forms).
- Customize design tokens and themes in [Styling & Themes](/documents/basic/styling-and-themes).
- Inspect `data-state` contracts, `cls` / part-class hooks, and headless authoring patterns in [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
