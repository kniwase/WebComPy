# Proposal: Standard CSS Design System, Theme Presets, and Layout Primitives

## Why

`webcompy.ui` currently leaves application layout, typography, buttons, and visual styling almost entirely to users, creating friction when building data dashboards or scientific tools quickly. With the 6-layer cascade (`reset, tokens, layout, components, prose, app`) established in `refactor-component-styling`, `webcompy.ui` can ship an opt-in standard design system out of the box—complete with semantic tokens, theme presets, density modes, and foundational layout/typography/action components—while preserving headless composability.

## What Changes

- **2nd-generation design tokens & typed `webcompy.ui.tokens`**: Expand `tokens.css` with semantic surface elevation, accent/status, z-index, focus-ring, and density tokens, and expose typed Python token constants in `webcompy.ui.tokens`.
- **Theme presets & density modes**: Extend `ThemeManager` with built-in theme presets (`default`, `slate`, `scientific`) and density modes (`comfortable`, `compact`) alongside light/dark/system resolution, with SSR/CSR parity.
- **Standard layout & prose stylesheets**: Ship `layout.css` in `@layer layout` and align `prose.css` within the 6-layer cascade so applications get cohesive spacing, typography, and shell ergonomics by default.
- **Foundational UI components (headless + themed pairs)**:
  - Shell & layout: `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`
  - Typography: `Heading`, `Text`, `Code`, `Kbd`
  - Identity & actions: `Avatar`, `Button`, `IconButton`, `ButtonGroup`, `ThemeSwitch`

## Behavior Boundaries Affected

- `api`: Adds `webcompy.ui.tokens`, `ThemePreset` / `Density` options on `ThemeManager`, and headless/themed exports for `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`, `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, and `ThemeSwitch`.
- `contract`: Ships `layout.css` inside `@layer layout` and expands `tokens.css` custom properties with deterministic light/dark and preset overrides.
- `end-user`: Provides keyboard-accessible buttons, collapsible responsive sidebar navigation, and one-click theme switching.

## Non-goals

- Adding parameter controls (`Slider`, `NumberInput`), data tables, or scientific viewers (covered by Changes 4–7).
- Replacing or breaking existing `webcompy.ui` primitives (`Spinner`, `FileInput`, `Modal`, `Drawer`, `Dropdown`, `Toast`).
