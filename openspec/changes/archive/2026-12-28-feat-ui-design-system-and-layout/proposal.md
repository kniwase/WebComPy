# Proposal: Standard CSS Design System, Theme Presets, and Layout Primitives

## Why

`webcompy.ui` currently leaves application layout, typography, buttons, and visual styling almost entirely to users, creating friction when building data dashboards or scientific tools quickly. With the 6-layer cascade (`reset, tokens, layout, components, prose, app`) and `prose.css` alignment established in `refactor-component-styling`, `webcompy.ui` can ship an opt-in standard design system out of the box—complete with semantic tokens, theme presets, density modes, and foundational layout/typography/action components—while preserving headless composability.

## What Changes

- **2nd-generation design tokens & typed `webcompy.ui.tokens`**: Expand `tokens.css` with semantic surface elevation, status (`info`, `success`, `warning`, `danger`), focus-ring, control-height, z-index, and chart palette tokens, and expose typed Python token constants via lazy `webcompy.ui.tokens`.
- **App-config & `ThemeManager` presets and density modes**: Extend `WebComPyAppConfig.theme` (`REQ-CONFIG-023`) and `ThemeManager` with `ThemePreset` (`"default"`, `"slate"`, `"scientific"`) and `Density` (`"comfortable"`, `"compact"`) alongside light/dark/system resolution, with zero extra CSS for `("default", "comfortable")`, pre-paint SSR/CSR parity, and no cookies/`localStorage` for preset or density.
- **Standard layout stylesheet**: Ship `layout.css` (wrapping its rules in `@layer layout { ... }` and imported by `index.css` via plain `@import url("./layout.css");`) while keeping `prose.css` opt-in as established in `refactor-component-styling`.
- **Foundational UI components (headless + themed pairs)**:
  - Shell & layout: `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`
  - Typography: `Heading`, `Text`, `Code`, `Kbd`
  - Identity & actions: `Avatar`, `Button`, `IconButton`, `ButtonGroup`, `ThemeSwitch`

## Behavior Boundaries Affected

- `api`: Adds lazy `webcompy.ui.tokens`, `ThemePreset`/`Density` options on `WebComPyAppConfig.theme` and `ThemeManager`, and headless/themed exports (`TypedDict` props with `cls`/`cls_*`) for `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`, `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, and `ThemeSwitch`.
- `contract`: Ships `layout.css` inside `@layer layout` and expands `tokens.css` custom properties with deterministic light/dark, preset, and density overrides matching pre-paint SSR output.
- `end-user`: Provides keyboard-accessible buttons, collapsible responsive sidebar navigation, and one-click theme switching.

## Non-goals

- Adding parameter controls (`Slider`, `NumberInput`), data tables, or scientific viewers (covered by `feat-ui-parameter-controls`, `feat-ui-workbench-and-data`, `feat-ui-science-and-rich-views`, and `feat-ui-advanced-and-chat`).
- Replacing or breaking existing `webcompy.ui` primitives (`Spinner`, `FileInput`, `Modal`, `Drawer`, `Dropdown`, `Toast`).
- Changing `prose.css` opt-in delivery or six-layer cascade ordering already established in `refactor-component-styling`.
