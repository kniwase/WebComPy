# ui-design-system-layout Specification

## Purpose

Standard `layout.css` cascade integration and three-namespace headless/themed foundational UI components for application shells, layout primitives, typography, avatars, buttons, and theme switching.

## Requirements

### Requirement: layout.css SHALL ship in the layout layer alongside prose.css in the six-layer cascade [REQ-UILAYOUT-001]

- **Boundary**: `contract`

The bundled UI stylesheet (`/_webcompy-ui/index.<hash>.css`) SHALL inline `layout.css` inside `@layer layout` under the six-layer cascade (`reset, tokens, layout, components, prose, app`) in serving, SSG, and `single_file=True` HTML builds without emitting a separate `/_webcompy-ui/layout.css` file. `prose.<hash>.css` SHALL ship as a separate hashed bundle under `/_webcompy-ui/`, enabled by default via `WebComPyAppConfig.use_prose_style=True` and omitted when `False`.

#### Scenario: [Contract] Bundled stylesheet declares layout layer rules across serving, SSG, and single-file builds

- **WHEN** the UI stylesheet bundle is served, materialized by SSG, or inlined into a single-file HTML build with default and opted-out `use_prose_style`
- **THEN** `index.<hash>.css` SHALL inline `@layer layout` rules after `@layer tokens` and before `@layer components` with no `@import url(`, no standalone `/_webcompy-ui/layout.css` SHALL be served or emitted, and `prose.<hash>.css` SHALL remain separate (linked or inlined when `use_prose_style=True`, omitted when `False`)

### Requirement: AppShell and Sidebar SHALL provide a responsive application shell with collapsible navigation [REQ-UILAYOUT-002]

- **Boundary**: `end-user`

`AppShell` SHALL arrange optional `header`, `sidebar`, and `main` slots (omitting absent regions) in a CSS Grid layout. `Sidebar` SHALL support controlled/uncontrolled collapse, `aria-expanded`/`aria-controls` targeting its region ID, and `drawer_mode: bool = False` (closing on `Escape` and restoring toggle focus; CSS breakpoints handle layout without `use_media_query`).

#### Scenario: [EndUser] Toggling Sidebar updates collapsed state and ARIA attributes

- **WHEN** `AppShell` omits `header`, `Sidebar` toggles in desktop or `drawer_mode=True` mode, and `Escape` fires while the drawer is open
- **THEN** absent slots SHALL emit no empty region, `aria-expanded` SHALL toggle with `aria-controls` matching the sidebar `id`, and `Escape` SHALL close the drawer and restore focus to the toggle

### Requirement: Container, Stack, Grid, and Divider SHALL provide tokenized layout primitives [REQ-UILAYOUT-003]

- **Boundary**: `api`

`webcompy.ui` SHALL provide `Container` (max-width presets `"sm"`, `"md"`, `"lg"`, `"xl"`, `"full"`), `Stack` (`direction` `"vertical"`/`"horizontal"`, gap, alignment), `Grid` (positive integer `columns`, raising `ValueError` for `columns <= 0`, plus gap), and `Divider` (`orientation` `"horizontal"`/`"vertical"` with `role="separator"` and `aria-orientation`). Invalid preset/orientation values SHALL raise `ValueError`.

#### Scenario: [API] Layout primitives emit semantic attributes and reject invalid options

- **WHEN** `Container`, `Stack`, `Grid`, and `Divider` render with valid props and `Grid({"columns": 0})` or `Divider({"orientation": "diagonal"})` is invoked
- **THEN** valid renders SHALL emit structural elements with tokenized layout classes and `Divider` `role="separator"`/`aria-orientation`, while invalid options SHALL raise `ValueError`

### Requirement: Heading, Text, Code, and Kbd SHALL provide semantic typography primitives [REQ-UILAYOUT-004]

- **Boundary**: `api`

`webcompy.ui` SHALL provide `Heading` (integer `level` `1..6`, excluding `bool`, rendering `<h1>`–`<h6>` and raising `ValueError` otherwise), `Text` (`variant` `"body"`, `"muted"`, or `"caption"`, raising `ValueError` otherwise), `Code` (inline `<code>`), and `Kbd` (`<kbd>` keyboard shortcut styling).

#### Scenario: [API] Heading renders matching semantic heading tag and rejects invalid levels

- **WHEN** `Heading({"level": 2})` and `Text({"variant": "muted"})` render, and `Heading({"level": 0})`, `Heading({"level": 7})`, or `Heading({"level": True})` are invoked
- **THEN** `level=2` SHALL render `<h2>`, `Text` SHALL apply muted styling, and out-of-range or `bool` levels SHALL raise `ValueError`

### Requirement: Avatar SHALL render an image or deterministic initials fallback [REQ-UILAYOUT-005]

- **Boundary**: `end-user`

`Avatar` SHALL display an `<img>` when `src` is provided and loaded, and fall back to deterministic uppercase initials with `aria-label` when `src` is omitted or fails to load: trimming/collapsing whitespace, using first + last word initials for multi-word names, first up-to-two characters for single-word names (`"A"` -> `"A"`), and `"?"` for empty/whitespace-only names.

#### Scenario: [EndUser] Avatar falls back to deterministic initials when src is absent or fails

- **WHEN** `Avatar` renders without `src` for `"  Ada   Lovelace "`, `"Ada"`, `"A"`, and `"   "`, or when an `<img>` error event fires
- **THEN** it SHALL render `"AL"`, `"AD"`, `"A"`, and `"?"` respectively inside the fallback element with `aria-label`

### Requirement: Button, IconButton, and ButtonGroup SHALL implement interactive button semantics [REQ-UILAYOUT-006]

- **Boundary**: `end-user`

`Button` and `IconButton` SHALL default to `type="button"` (supporting `"submit"`/`"reset"`), variants (`"primary"`, `"secondary"`, `"ghost"`, `"danger"`), sizes (`"sm"`, `"md"`, `"lg"`), `disabled`, and `loading` (setting `aria-busy="true"`, `disabled`, and blocking clicks). `ButtonGroup` SHALL wrap grouped buttons with `role="group"`.

#### Scenario: [EndUser] Loading and disabled buttons block click invocation

- **WHEN** a `Button` or `IconButton` with `loading=True` or `disabled=True` is clicked inside a `ButtonGroup`
- **THEN** `on_click` SHALL NOT execute, the loading button SHALL carry `type="button"`, `aria-busy="true"`, and `disabled`, and `ButtonGroup` SHALL expose `role="group"`

### Requirement: ThemeSwitch SHALL toggle DI-provided ThemeManager state [REQ-UILAYOUT-007]

- **Boundary**: `end-user`

`ThemeSwitch` SHALL read `(signal, controller)` from `use_theme()` (supporting `"toggle"` and `"cycle"` modes) and update `ThemeManager.value` on activation without setting `data-theme` attributes.

#### Scenario: [EndUser] ThemeSwitch updates active ThemeManager mode

- **WHEN** `ThemeSwitch({"mode": "toggle"})` and `ThemeSwitch({"mode": "cycle"})` are activated under a DI-provided `ThemeManager`
- **THEN** `ThemeManager.value` SHALL transition via the controller without writing any `data-theme` attribute

### Requirement: Layout and action components SHALL enforce API validation and three-namespace parity [REQ-UILAYOUT-008]

- **Boundary**: `api`

`IconButton` SHALL raise `ValueError` for blank `aria_label`; `Button`/`IconButton` SHALL raise `ValueError` for invalid `variant`/`size`; `ThemeSwitch` SHALL raise `LookupError` when no `ThemeManager` is provided. All 15 components SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui`.

#### Scenario: [API] API validation errors and three-namespace cls parity hold for all 15 components

- **WHEN** blank `IconButton` `aria_label`, invalid `Button` variant, and `ThemeSwitch` without `ThemeManager` run, and all 15 components are tested for `cls`/`cls_*`, `class_name`/`class_*` `TypeError`, and three-namespace exports
- **THEN** `ValueError`/`LookupError`/`TypeError` SHALL be raised as specified, `cls`/`cls_*` SHALL follow defaults, and every component SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element names
