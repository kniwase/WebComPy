# component-styling Specification

## Purpose

Unified pure-Python CSS authoring (`webcompy.css`: `css`, `css.raw`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), `@define_component(cls=...)`, per-`RenderContext` Critical CSS collection, and reactive CSS custom property binding replacing runtime `scoped_style`.

## ADDED Requirements

### Requirement: css() SHALL hash declarations into deterministic class names emitted in the app layer [REQ-CSSSTYLE-001]

- **Boundary**: `api`

`css(declarations=None, /, **kwargs)` SHALL convert snake_case keys to kebab-case (`--*` verbatim; kwargs override mapping), reject non-mappings or non-string keys with `TypeError`, return empty `CssClass("")` for empty input, and else SHA-256 hash canonical declarations (first 8 hex chars) into an immutable `str` subclass `CssClass` (`wc-<hash8>`) rendered in `@layer app`. `webcompy.elements` SHALL export `ClassValue` in `__all__`.

#### Scenario: [API] Identical declarations yield identical CssClass tokens across runs

- **WHEN** `css({"display": "flex", "gap": "8px"})` and `css(gap="8px", display="flex")` run, `css()` runs empty, `css({"--my_var": "1"}, display="block")` runs, and `css(123)` runs
- **THEN** identical declarations SHALL return equal `CssClass` (`wc-<hash8>`) emitted once in `@layer app`, empty input SHALL return `""`, `--my_var` SHALL stay verbatim, and `css(123)` SHALL raise `TypeError`
- **AND** `ClassValue` SHALL be present in `webcompy.elements.__all__`

### Requirement: css.raw() SHALL register raw CSS blocks inside the app layer [REQ-CSSSTYLE-002]

- **Boundary**: `api`

`webcompy.css.css.raw(css_text)` SHALL reject non-`str` inputs with `TypeError`, treat empty or whitespace-only strings as no-ops, no-op outside an active `RenderContext`, deduplicate identical blocks, wrap authored rules inside `@layer app` without rewriting selectors, and escape `</style>` in serialized `<style>` output.

#### Scenario: [API] Raw CSS block registers under @layer app

- **WHEN** `css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")` runs twice during render, blank text and `"</style>"` payloads run, and `css.raw(123)` runs
- **THEN** the rule SHALL emit once verbatim inside `@layer app`, blank input SHALL emit nothing, `</style>` SHALL be escaped, and `css.raw(123)` SHALL raise `TypeError`

### Requirement: StyleSheet SHALL declare typed component class maps with nested selectors and at-rules [REQ-CSSSTYLE-003]

- **Boundary**: `api`

Subclassing `webcompy.css.StyleSheet` SHALL compile class-level declaration mappings into inherited deterministic `wc-<hash8>` `CssClass` attributes supporting `&:hover` and `:hover` pseudo-classes, `&` parent references, and `@media`, `@container`, and `@supports` blocks. Empty subclasses SHALL be valid; methods, docstrings, and underscore-prefixed names SHALL be ignored.

#### Scenario: [API] StyleSheet compiles nested pseudo-selectors and media queries

- **WHEN** a `StyleSheet` subclass inherits a base rule, adds a method and a `card` rule with `&:hover`, `:focus-visible`, and `@media (max-width: 640px)`, and renders `Styles.card`
- **THEN** `Styles.card` SHALL be a `CssClass` matching `wc-<hash8>`, emit base, pseudo, and media blocks inside `@layer app`, preserve inherited rules, and ignore methods and docstrings

### Requirement: GlobalStyleSheet SHALL declare application-wide rules emitted in the app layer [REQ-CSSSTYLE-004]

- **Boundary**: `api`

Subclassing `webcompy.css.GlobalStyleSheet` SHALL declare global selector mappings (such as `:root`, `body`, element selectors, and `@font-face`, `@property`, `@page`, and `@counter-style` at-rules) that compile verbatim into `@layer app` without hashing selector names.

#### Scenario: [API] GlobalStyleSheet preserves authored global selectors

- **WHEN** a `GlobalStyleSheet` defines rules for `body`, `a:focus-visible`, and `@font-face`
- **THEN** compiling the stylesheet SHALL emit `body`, `a:focus-visible`, and `@font-face` verbatim inside `@layer app`

### Requirement: keyframes() SHALL register deterministic CSS keyframe animations [REQ-CSSSTYLE-005]

- **Boundary**: `api`

`webcompy.css.keyframes(frames)` SHALL raise `ValueError` on empty frames, execute at module scope without an active `RenderContext`, SHA-256 hash canonical frames (first 8 hex chars) into `@keyframes wc-kf-<hash8>`, return `wc-kf-<hash8>`, and collect the rule into `RenderContext` when referenced by a rendered rule.

#### Scenario: [API] Keyframes animation name matches emitted @keyframes rule

- **WHEN** `name = keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})` runs at module scope, is referenced by a rendered rule, and `keyframes({})` runs
- **THEN** `name` SHALL equal `wc-kf-<hash8>`, collected CSS SHALL define `@keyframes wc-kf-<hash8>` with both stops, and `keyframes({})` SHALL raise `ValueError`

### Requirement: define_component SHALL accept an optional cls argument for host wrapper styling [REQ-CSSSTYLE-006]

- **Boundary**: `api`

`@define_component(cls=...)` SHALL accept static `ClassValue`, reject reactive `SignalBase` with `TypeError`, apply resolved classes onto the custom-element host wrapper alongside any zero-specificity `:where(.wc-<hash8>)` `display` rule (across element, `FragmentElement`, text, or `Teleport` roots), register `CssClass` rules in `RenderContext`, and emit zero `webcompy-cid-*` attributes.

#### Scenario: [API] Component host wrapper receives static ClassValue cls without cid attribute and rejects SignalBase

- **WHEN** `@define_component(display="block", cls=CardStyles.root)` renders a `div` or `FragmentElement` root and `@define_component(cls=Signal("bad"))` is evaluated
- **THEN** the `<tag-name webcompy-component>` host wrapper SHALL carry the zero-specificity `:where(...)` `display` rule and `CardStyles.root` (so author `cls` wins regardless of stylesheet order, zero `webcompy-cid-*`), `CardStyles.root` SHALL register in `RenderContext`, and `Signal("bad")` SHALL raise `TypeError`

### Requirement: Critical CSS SHALL be collected per RenderContext in SSR and injected idempotently in CSR [REQ-CSSSTYLE-007]

- **Boundary**: `contract`

CSS rules referenced during rendering SHALL collect into the active `RenderContext` in deterministic first-seen order (with zero-specificity `:where(...)` on `display` kwarg rules so author `cls` overrides are order-independent). SSR and single-file builds SHALL emit `<style data-webcompy-css>` escaping `</style>` without `eval`, omitting it when empty. Hydration SHALL adopt rule IDs; CSR SHALL inject each ID once.

#### Scenario: [Contract] Independent RenderContexts collect isolated rule sets

- **WHEN** two separate `RenderContext` instances render disjoint `StyleSheet` rules and a third renders zero `webcompy.css` rules
- **THEN** each disjoint SSR output SHALL emit only its own first-seen rules inside `<style data-webcompy-css>`, and the empty render SHALL omit `<style data-webcompy-css>`

#### Scenario: [Contract] Repeated CSR renders do not duplicate style rules

- **WHEN** a component using `StyleSheet` mounts twice in the same browser `RenderContext`
- **THEN** the managed `<style data-webcompy-css>` element SHALL contain each rule once

### Requirement: Dynamic per-instance styling SHALL bind reactive CSS custom properties via inline style [REQ-CSSSTYLE-008]

- **Boundary**: `api`

Elements SHALL accept `Signal` or `Computed` values for CSS custom property keys (`--*`) in their `style` mapping, updating the element's inline custom property when the value changes and removing it when the value becomes `None`, `False`, or `""`, without regenerating stylesheet blocks.

#### Scenario: [API] Signal-bound CSS custom property updates element inline style

- **WHEN** an element binds `style={"--accent": accent_signal}` and `accent_signal.value` changes `"#111"` -> `"#222"` -> `None`
- **THEN** the inline `--accent` property SHALL update to `"#222"` and then be removed without modifying `<style data-webcompy-css>`
