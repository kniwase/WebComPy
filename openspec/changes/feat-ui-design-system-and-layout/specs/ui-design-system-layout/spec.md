# ui-design-system-layout Specification

## Purpose

Standard `layout.css` cascade integration and three-namespace headless/themed foundational UI components for application shells, layout primitives, typography, avatars, buttons, and theme switching.

## ADDED Requirements

### Requirement: layout.css SHALL ship in the layout layer alongside prose.css in the six-layer cascade [REQ-UILAYOUT-001]

- **Boundary**: `contract`

The default UI stylesheet bundle (`index.css`) SHALL import `layout.css` wrapped in `@layer layout` under the six-layer cascade (`reset, tokens, layout, components, prose, app`), serve `layout.css` at `/_webcompy-ui/layout.css`, copy it in SSG builds, and inline it in single-file HTML builds, while `prose.css` SHALL remain opt-in at `/_webcompy-ui/prose.css`.

#### Scenario: [Contract] Bundled stylesheet declares layout layer rules across serving, SSG, and single-file builds

- **WHEN** the default UI stylesheet bundle is assembled, served, copied by SSG, or inlined into a single-file HTML build
- **THEN** `layout.css` rules SHALL reside inside `@layer layout` after `@layer tokens` and before `@layer components`, `/_webcompy-ui/layout.css` SHALL be served/copied, single-file HTML SHALL inline its rules, and `prose.css` SHALL NOT be auto-imported

### Requirement: AppShell and Sidebar SHALL provide a responsive application shell with collapsible navigation [REQ-UILAYOUT-002]

- **Boundary**: `end-user`

`AppShell` SHALL arrange optional `header`, `sidebar`, and `main` slots in a responsive CSS Grid layout, and `Sidebar` SHALL support controlled or uncontrolled collapsed state, collapse to a toggleable drawer region on narrow viewports, and bind its toggle control via `aria-expanded` and `aria-controls` targeting the sidebar content ID.

#### Scenario: [EndUser] Toggling Sidebar updates collapsed state and ARIA attributes

- **WHEN** a user activates the `Sidebar` collapse toggle on desktop or narrow-viewport drawer mode
- **THEN** the sidebar collapsed state and `aria-expanded` attribute SHALL toggle deterministically and `aria-controls` SHALL match the sidebar region's `id`

### Requirement: Container, Stack, Grid, and Divider SHALL provide tokenized layout primitives [REQ-UILAYOUT-003]

- **Boundary**: `api`

`webcompy.ui` SHALL provide `Container` (max-width presets), `Stack` (horizontal/vertical flex with gap and alignment), `Grid` (responsive column count and gap), and `Divider` (horizontal/vertical separator with `role="separator"`).

#### Scenario: [API] Layout primitives emit semantic attributes and tokenized classes

- **WHEN** `Container`, `Stack`, `Grid`, and `Divider` are rendered with spacing and orientation props
- **THEN** each SHALL render its structural element with tokenized layout classes and `Divider` SHALL emit `role="separator"` with `aria-orientation`

### Requirement: Heading, Text, Code, and Kbd SHALL provide semantic typography primitives [REQ-UILAYOUT-004]

- **Boundary**: `api`

`webcompy.ui` SHALL provide `Heading` (levels `1..6` rendering `<h1>`–`<h6>`, raising `ValueError` for levels outside `1..6`), `Text` (body, muted, caption variants), `Code` (inline `<code>`), and `Kbd` (`<kbd>` keyboard shortcut styling).

#### Scenario: [API] Heading renders matching semantic heading tag and rejects invalid levels

- **WHEN** `Heading(level=2, ...)` is rendered and `Heading(level=0, ...)` or `Heading(level=7, ...)` is invoked
- **THEN** `level=2` SHALL render an `<h2>` with tokenized typography classes and levels outside `1..6` SHALL raise `ValueError`

### Requirement: Avatar SHALL render an image or deterministic initials fallback [REQ-UILAYOUT-005]

- **Boundary**: `end-user`

`Avatar` SHALL display an `<img>` when `src` is provided and loaded, and SHALL fall back to deterministic uppercase initials with `aria-label` when `src` is omitted or fails to load: first + last word initials for multi-word names, first two characters for single-word names, and `"?"` for empty/whitespace-only names.

#### Scenario: [EndUser] Avatar falls back to deterministic initials when src is absent or fails

- **WHEN** `Avatar` is rendered without `src` for `"Ada Lovelace"`, `"Ada"`, and `""`, or when an `<img>` error event fires
- **THEN** it SHALL render `"AL"`, `"AD"`, and `"?"` respectively inside the fallback element with `aria-label`

### Requirement: Button, IconButton, and ButtonGroup SHALL implement variant, size, loading, and group semantics [REQ-UILAYOUT-006]

- **Boundary**: `end-user`

`Button` and `IconButton` SHALL support variants (`primary`, `secondary`, `ghost`, `danger`), sizes (`sm`, `md`, `lg`), `disabled`, and `loading` (setting `aria-busy="true"` and blocking clicks); `IconButton` SHALL require a non-blank `aria_label` (raising `ValueError` if empty/whitespace); `ButtonGroup` SHALL wrap grouped buttons with `role="group"`.

#### Scenario: [EndUser] Loading Button blocks click invocation and IconButton rejects blank aria_label

- **WHEN** a `Button` with `loading=True` is clicked or `IconButton` is constructed with an empty or whitespace-only `aria_label`
- **THEN** `on_click` SHALL NOT execute, the loading button SHALL carry `aria-busy="true"` and `disabled`, and blank `aria_label` SHALL raise `ValueError`

### Requirement: ThemeSwitch SHALL toggle ThemeManager state and all layout components SHALL ship as headless/themed pairs [REQ-UILAYOUT-007]

- **Boundary**: `api`

`ThemeSwitch` SHALL read and update `ThemeManager` (`Theme.LIGHT`/`DARK`/`SYSTEM`) via `use_theme()`, updating `ThemeManager.value`; every component in `ui-design-system-layout` SHALL accept `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (`ui.<Name> is ui.components.<Name>`, `is not ui.headless.<Name>`).

#### Scenario: [API] ThemeSwitch updates DI-provided ThemeManager and three-namespace cls parity holds

- **WHEN** `ThemeSwitch` switches mode to `Theme.DARK` via `use_theme()` and all 15 components are tested for `cls`/`cls_*` pass-through, `class_name` rejection, and three-namespace exports
- **THEN** `ThemeManager.value` SHALL equal `Theme.DARK`, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and every component SHALL satisfy `ui.<Name> is ui.components.<Name>` and `ui.<Name> is not ui.headless.<Name>`
