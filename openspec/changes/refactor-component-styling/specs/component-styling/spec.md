# component-styling Specification

## Purpose

Unified pure-Python CSS authoring (`webcompy.css`: `css`, `css.raw`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), `@define_component(cls=...)`, per-`RenderContext` Critical CSS collection, and reactive CSS custom property binding replacing runtime `scoped_style`.

## ADDED Requirements

### Requirement: css() SHALL hash declarations into deterministic class names emitted in the app layer [REQ-CSSSTYLE-001]

- **Boundary**: `api`

`webcompy.css.css(declarations=None, /, **kwargs)` SHALL accept a CSS declaration mapping and/or keyword arguments (converting Python snake_case keys to kebab-case), canonicalize declarations, compute a deterministic 8-character hex hash class name `.wc-<hash8>`, and return an immutable `CssClass` (`str` subclass accepted anywhere `ClassValue` is accepted) that registers its `@layer app` rule in the active `RenderContext` when rendered.

#### Scenario: [API] Identical declarations yield identical CssClass tokens across runs

- **WHEN** `css({"display": "flex", "gap": "8px"})` is called twice with keys in different insertion orders and rendered
- **THEN** both calls SHALL return `CssClass` values equal to the exact same `wc-<hash8>` string and emit one deduplicated rule in `@layer app`

### Requirement: css.raw() SHALL register raw CSS blocks inside the app layer [REQ-CSSSTYLE-002]

- **Boundary**: `api`

`webcompy.css.css.raw(css_text)` SHALL register an authored CSS rule block wrapped inside `@layer app` in the active render context without rewriting selectors.

#### Scenario: [API] Raw CSS block registers under @layer app

- **WHEN** `css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")` is invoked during rendering
- **THEN** the collected stylesheet output SHALL wrap the exact rule inside `@layer app`

### Requirement: StyleSheet SHALL declare typed component class maps with nested selectors and at-rules [REQ-CSSSTYLE-003]

- **Boundary**: `api`

Subclassing `webcompy.css.StyleSheet` SHALL transform class-level declaration dictionaries into deterministic `wc-<hash8>` `CssClass` attributes supporting pseudo-classes (`:hover`, `:focus-visible`), `&` parent references, and nested `@media`, `@container`, and `@supports` blocks.

#### Scenario: [API] StyleSheet compiles nested pseudo-selectors and media queries

- **WHEN** a `StyleSheet` defines a `card` rule containing `&:hover` and `@media (max-width: 640px)` entries and `Styles.card` is rendered
- **THEN** `Styles.card` SHALL be a `CssClass` equal to `wc-<hash8>` and emit valid CSS rules for base, hover, and media blocks in `@layer app`

### Requirement: GlobalStyleSheet SHALL declare application-wide rules emitted in the app layer [REQ-CSSSTYLE-004]

- **Boundary**: `api`

Subclassing `webcompy.css.GlobalStyleSheet` SHALL declare global selector mappings (such as `:root`, `body`, or element selectors) that compile into `@layer app` CSS blocks without hashing selector names.

#### Scenario: [API] GlobalStyleSheet preserves authored global selectors

- **WHEN** a `GlobalStyleSheet` defines rules for `body` and `a:focus-visible`
- **THEN** compiling the stylesheet SHALL emit `body` and `a:focus-visible` selectors verbatim inside `@layer app`

### Requirement: keyframes() SHALL register deterministic CSS keyframe animations [REQ-CSSSTYLE-005]

- **Boundary**: `api`

`webcompy.css.keyframes(frames)` SHALL compile a keyframe mapping (such as `from`/`to` or percentage stops) into a deterministic `@keyframes wc-kf-<hash8>` rule and return the animation identifier string.

#### Scenario: [API] Keyframes animation name matches emitted @keyframes rule

- **WHEN** `keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})` is invoked
- **THEN** the returned name SHALL equal `wc-kf-<hash8>` and the collected CSS SHALL define `@keyframes wc-kf-<hash8>` with both stops

### Requirement: define_component SHALL accept an optional cls argument for root styling [REQ-CSSSTYLE-006]

- **Boundary**: `api`

`@define_component(cls=...)` SHALL accept static `ClassValue` (`str`, `CssClass`, nested sequences, or `dict[str, bool]`), reject any reactive `SignalBase` inside decorator `cls` with `TypeError`, merge resolved classes onto the component's rendered root element ahead of per-instance root classes while registering `CssClass` rules in the active `RenderContext`, and stamp zero `webcompy-cid-*` attributes.

#### Scenario: [API] Component root receives static ClassValue cls without cid attribute and rejects SignalBase

- **WHEN** `@define_component(cls=CardStyles.root)` renders a root `div(cls="instance")` and `@define_component(cls=Signal("bad"))` is evaluated
- **THEN** the rendered `div` SHALL carry `CardStyles.root` followed by `"instance"` with zero `webcompy-cid-*` attributes, `CardStyles.root` SHALL register in the active `RenderContext`, and `@define_component(cls=Signal("bad"))` SHALL raise `TypeError`

### Requirement: Critical CSS SHALL be collected per RenderContext in SSR and injected idempotently in CSR [REQ-CSSSTYLE-007]

- **Boundary**: `contract`

CSS rules referenced during rendering SHALL be collected into the active `RenderContext` rather than a process-global mutable singleton. SSR and single-file builds SHALL emit only referenced rules inside `<style data-webcompy-css>` without `eval` or inline handlers (preserving configured CSP nonces). Browser hydration SHALL adopt pre-rendered rule IDs without duplicating rules, and CSR SHALL inject each new rule ID at most once.

#### Scenario: [Contract] Independent RenderContexts collect isolated rule sets

- **WHEN** two separate `RenderContext` instances render components using disjoint `StyleSheet` rules
- **THEN** each SSR output SHALL contain only its own referenced rules inside `<style data-webcompy-css>`

#### Scenario: [Contract] Repeated CSR renders do not duplicate style rules

- **WHEN** a component using `StyleSheet` mounts twice in the same browser `RenderContext`
- **THEN** the managed `<style data-webcompy-css>` element SHALL contain each rule once

### Requirement: Dynamic per-instance styling SHALL bind reactive CSS custom properties via inline style [REQ-CSSSTYLE-008]

- **Boundary**: `api`

Elements SHALL accept `Signal` or `Computed` values for CSS custom property keys (`--*`) in their `style` mapping and update the element's inline custom property when the reactive value changes without regenerating stylesheet blocks.

#### Scenario: [API] Signal-bound CSS custom property updates element inline style

- **WHEN** an element binds `style={"--accent": accent_signal}` and `accent_signal.value` changes from `"#111"` to `"#222"`
- **THEN** the element's inline `--accent` property SHALL update to `"#222"` without modifying `<style data-webcompy-css>`
