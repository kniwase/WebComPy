# component-styling-testing Specification

## Purpose

Verification specification for `component-styling`: every `REQ-CSSSTYLE-*` requirement maps 1-to-1 to a deterministic tier-1 or tier-2 test verifying hashing, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`, `@define_component(cls=...)`, per-`RenderContext` Critical CSS isolation, and reactive custom properties.

## ADDED Requirements

### Requirement: css() deterministic hashing and app layer verification [TEST-CSSSTYLE-001]

- **Traces**: `REQ-CSSSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; dict and snake_case kwargs equivalence, key-order invariance, `CssClass` (`isinstance(..., str)`), `wc-<hash8>` format, `@layer app` wrapping, rule deduplication
- **Pass-Criteria**: SHALL hold: differently ordered identical dicts return equal `CssClass` (`wc-<hash8>`) instances; rendering wraps the rule in `@layer app` once in the active `RenderContext`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `css()` is called with equivalent declaration dicts in different key orders and rendered
- **THEN** every stated pass criterion SHALL hold with exact class-name, `CssClass` type, and CSS output equality

### Requirement: css.raw() app layer registration verification [TEST-CSSSTYLE-002]

- **Traces**: `REQ-CSSSTYLE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; raw selector preservation, `@layer app` wrapping, combinator and pseudo-class passthrough
- **Pass-Criteria**: SHALL hold: emitted CSS contains the exact authored selector and declaration inside `@layer app` without selector rewriting.

#### Scenario: Traced requirement 002 holds

- **WHEN** `css.raw()` registers a complex selector rule during render
- **THEN** the collected CSS output SHALL match the exact pass criteria

### Requirement: StyleSheet nested selector and at-rule compilation verification [TEST-CSSSTYLE-003]

- **Traces**: `REQ-CSSSTYLE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; base rule, `CssClass` attribute type, `&:hover`, `:focus-visible`, `@media`, `@container`, `@supports` nesting
- **Pass-Criteria**: SHALL hold: each `StyleSheet` attribute resolves to a `CssClass` matching `wc-<hash8>`; compiled CSS contains valid base, pseudo-selector, and nested at-rule blocks inside `@layer app`.

#### Scenario: Traced requirement 003 holds

- **WHEN** a `StyleSheet` subclass with nested pseudo-selectors and at-rules is compiled and rendered
- **THEN** every generated `CssClass` attribute and CSS block SHALL satisfy the pass criteria

### Requirement: GlobalStyleSheet selector compilation verification [TEST-CSSSTYLE-004]

- **Traces**: `REQ-CSSSTYLE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `:root`, `body`, element and pseudo-class global selectors inside `@layer app`
- **Pass-Criteria**: SHALL hold: compiled output preserves global selectors verbatim inside `@layer app` without `.wc-` class hashing.

#### Scenario: Traced requirement 004 holds

- **WHEN** a `GlobalStyleSheet` subclass is compiled
- **THEN** emitted CSS SHALL preserve every global selector inside `@layer app`

### Requirement: keyframes() deterministic registration verification [TEST-CSSSTYLE-005]

- **Traces**: `REQ-CSSSTYLE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `from`/`to` stops, percentage stops, deterministic `wc-kf-<hash8>` naming
- **Pass-Criteria**: SHALL hold: returned identifier matches `wc-kf-<hash8>` and collected CSS defines `@keyframes wc-kf-<hash8>` with all stops.

#### Scenario: Traced requirement 005 holds

- **WHEN** `keyframes()` compiles animation stops
- **THEN** the returned name and collected `@keyframes` rule SHALL match exactly

### Requirement: define_component cls option verification [TEST-CSSSTYLE-006]

- **Traces**: `REQ-CSSSTYLE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static `str`/`CssClass`/sequence/dict `cls`, merge before inner root `cls`, `RenderContext` collection, `SignalBase` `TypeError`, zero `webcompy-cid-*`
- **Pass-Criteria**: SHALL hold: root orders decorator classes before inner root classes, registers `CssClass` rules, rejects `SignalBase` with `TypeError`, and emits zero `webcompy-cid-*`.

#### Scenario: Traced requirement 006 holds

- **WHEN** components decorated with static `ClassValue` `cls` and reactive `SignalBase` `cls` are evaluated and rendered
- **THEN** root class ordering, `CssClass` collection, `SignalBase` `TypeError`, and complete absence of `webcompy-cid-*` SHALL hold

### Requirement: Per-RenderContext Critical CSS isolation and idempotency verification [TEST-CSSSTYLE-007]

- **Traces**: `REQ-CSSSTYLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; two isolated SSR `RenderContext` instances, hydration adoption of pre-rendered `<style data-webcompy-css>`, repeated CSR mounts, Strict CSP/single-file compatibility
- **Pass-Criteria**: SHALL hold: disjoint renders emit only their own rules in `<style data-webcompy-css>`; repeated mounts in one context produce a single rule entry per rule ID.

#### Scenario: Traced requirement 007 holds

- **WHEN** disjoint SSR renders and repeated CSR mounts execute
- **THEN** isolation and deduplication criteria SHALL hold deterministically

### Requirement: Reactive CSS custom property inline style verification [TEST-CSSSTYLE-008]

- **Traces**: `REQ-CSSSTYLE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Signal` custom property (`--*`), `Computed` custom property, signal mutation DOM update without stylesheet mutation
- **Pass-Criteria**: SHALL hold: mutating the bound signal updates the element's inline `--*` value while `<style data-webcompy-css>` text remains unchanged.

#### Scenario: Traced requirement 008 holds

- **WHEN** a signal bound to `style={"--accent": sig}` mutates
- **THEN** the element inline style SHALL reflect the new value and `<style data-webcompy-css>` SHALL remain unchanged
