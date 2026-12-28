# component-styling-testing Specification

## Purpose

Verification specification for `component-styling`: every `REQ-CSSSTYLE-*` requirement maps 1-to-1 to a deterministic tier-1 test verifying hashing, `CssClass`, `ClassValue` export, `StyleSheet`, `GlobalStyleSheet`, `keyframes`, `@define_component(cls=...)`, per-`RenderContext` Critical CSS isolation, and reactive custom properties.

## ADDED Requirements

### Requirement: css() deterministic hashing and app layer verification [TEST-CSSSTYLE-001]

- **Traces**: `REQ-CSSSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; dict/kwargs, override, `--*`, empty, `TypeError`, SHA-256 `wc-<hash8>`, `@layer app` dedup, `ClassValue` export
- **Pass-Criteria**: SHALL yield equal `wc-<hash8>` once in `@layer app`, override dict keys, keep `--*`, return `""` empty, raise `TypeError` invalid, and export `ClassValue` in `elements.__all__`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `css()` is called with equivalent dicts/kwargs, overrides, `--*` keys, empty input, and invalid input, and `webcompy.elements.__all__` is checked
- **THEN** every stated pass criterion SHALL hold with exact equality and exception types

### Requirement: css.raw() app layer registration verification [TEST-CSSSTYLE-002]

- **Traces**: `REQ-CSSSTYLE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; raw selector preservation, `@layer app` wrapping, duplicate dedup, empty/whitespace no-op, outside-context no-op, `</style>` escaping, non-`str` `TypeError`
- **Pass-Criteria**: SHALL hold: emitted CSS preserves authored selector once inside `@layer app`, escapes `</style>`, ignores empty/outside-context calls, and raises `TypeError` for non-`str`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `css.raw()` runs with valid, duplicate, blank, outside-context, `</style>`, and non-`str` inputs
- **THEN** every stated pass criterion SHALL hold exactly

### Requirement: StyleSheet nested selector and at-rule compilation verification [TEST-CSSSTYLE-003]

- **Traces**: `REQ-CSSSTYLE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `CssClass`, `&:hover`/`:focus-visible`, `@media`/`@container`/`@supports`, inheritance, empty, ignored attrs
- **Pass-Criteria**: SHALL resolve `wc-<hash8>` `CssClass`, keep inherited rules, allow empty subclass, ignore methods/docstrings/underscore attrs, and emit inside `@layer app`.

#### Scenario: Traced requirement 003 holds

- **WHEN** an inherited `StyleSheet` subclass with nested pseudo-selectors, at-rules, methods, and docstrings plus an empty subclass are compiled
- **THEN** every generated `CssClass` attribute and CSS block SHALL satisfy the pass criteria

### Requirement: GlobalStyleSheet selector compilation verification [TEST-CSSSTYLE-004]

- **Traces**: `REQ-CSSSTYLE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `:root`, `body`, element and pseudo-class global selectors, `@font-face`/`@property`/`@page`/`@counter-style` inside `@layer app`
- **Pass-Criteria**: SHALL hold: compiled output preserves global selectors and declaration-body at-rules verbatim inside `@layer app` without `.wc-` class hashing.

#### Scenario: Traced requirement 004 holds

- **WHEN** a `GlobalStyleSheet` subclass with global selectors and `@font-face` is compiled
- **THEN** emitted CSS SHALL preserve every selector and at-rule inside `@layer app`

### Requirement: keyframes() deterministic registration verification [TEST-CSSSTYLE-005]

- **Traces**: `REQ-CSSSTYLE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `from`/`to` and percentage stops, SHA-256 `wc-kf-<hash8>`, module-scope safety, reference-triggered collection, empty `ValueError`
- **Pass-Criteria**: SHALL hold: module-scope calls return `wc-kf-<hash8>` without active context, referencing the name in a rendered rule collects `@keyframes wc-kf-<hash8>`, and empty frames raise `ValueError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `keyframes()` runs at module scope, is referenced by a rendered rule, and runs with `{}`
- **THEN** the returned name, collected `@keyframes` rule, and `ValueError` SHALL match exactly

### Requirement: define_component cls option verification [TEST-CSSSTYLE-006]

- **Traces**: `REQ-CSSSTYLE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; host wrapper, `:where(...)` `display` overridden by `cls` regardless of first-seen order, all root kinds, `SignalBase` `TypeError`, zero `webcompy-cid-*`
- **Pass-Criteria**: SHALL apply `cls` on host wrapper across all roots, let author `cls` override `display` in any stylesheet order, collect `CssClass`, raise `TypeError` on `SignalBase`, zero `webcompy-cid-*`.

#### Scenario: Traced requirement 006 holds

- **WHEN** components decorated with `display` and static `ClassValue` `cls` (including a `cls` rule emitted before `display`) render element, `FragmentElement`, text, and `Teleport` roots, and `SignalBase` `cls` is evaluated
- **THEN** host wrapper styling, `:where(...)` order-independent `cls` override, `CssClass` collection, `SignalBase` `TypeError`, and absence of `webcompy-cid-*` SHALL hold

### Requirement: Per-RenderContext Critical CSS isolation and idempotency verification [TEST-CSSSTYLE-007]

- **Traces**: `REQ-CSSSTYLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; isolated SSR contexts, zero-rule omission, first-seen order, `</style>` escape, hydration adoption, CSR dedup
- **Pass-Criteria**: SHALL emit only referenced rules first-seen inside `<style data-webcompy-css>`, omit when empty, escape `</style>`, avoid `eval`, and inject each rule ID once.

#### Scenario: Traced requirement 007 holds

- **WHEN** disjoint SSR renders, a zero-rule render, hydration, and repeated CSR mounts execute
- **THEN** isolation, omission, ordering, escaping, and deduplication criteria SHALL hold deterministically

### Requirement: Reactive CSS custom property inline style verification [TEST-CSSSTYLE-008]

- **Traces**: `REQ-CSSSTYLE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Signal` custom property (`--*`), `Computed` custom property, mutation update, `None`/`False`/`""` removal without stylesheet mutation
- **Pass-Criteria**: SHALL hold: mutating the bound signal updates the inline `--*` value and setting `None`, `False`, or `""` removes it while `<style data-webcompy-css>` text remains unchanged.

#### Scenario: Traced requirement 008 holds

- **WHEN** a signal bound to `style={"--accent": sig}` mutates to a new string and then to `None`, `False`, and `""`
- **THEN** inline style updates and removals SHALL match expectations and `<style data-webcompy-css>` SHALL remain unchanged
