# app-styles-testing Specification

## Purpose

Verification specification for `app-styles`: each requirement traces exactly one `REQ-APPSTYLE-*` requirement to deterministic pass criteria. TEST-APPSTYLE-008 is tier-2 because applying a stored variant before first paint requires a real browser; the remaining checks run at tier-1 on CPython with constructed apps, fake ports, and generated HTML strings, without a browser or network access.

## Requirements

### Requirement: append_style registration verification [TEST-APPSTYLE-001]

- **Traces**: `REQ-APPSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 4 types, `PrePaintStyle`/`GlobalStyleSheet` dedup, per-app/multi-`RenderContext`, ids `0..2`, `TypeError`
- **Pass-Criteria**: SHALL emit unlayered `<style data-webcompy-dynamic="{id}">` (`0..2`), dedup `PrePaintStyle`, emit `GlobalStyleSheet` once per `RenderContext` (isolated per app), and raise `TypeError` on invalid types.

#### Scenario: Traced requirement 001 holds

- **WHEN** `app.append_style` receives duplicate `GlobalStyleSheet` before three dynamic entries (plus duplicate `PrePaintStyle`) and an invalid type, then two `RenderContext`s render for `app` plus one for a separate app
- **THEN** each `app` context SHALL emit `GlobalStyleSheet` once in `@layer app`, the separate app SHALL omit it, 0-based ids (`0..2`) SHALL stay unaffected, and invalid types SHALL raise `TypeError`

### Requirement: unlayered emission verification [TEST-APPSTYLE-002]

- **Traces**: `REQ-APPSTYLE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; raw dynamic CSS emission, absence of `@layer` wrapper
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated HTML contains `<style data-webcompy-dynamic="0">:root { --x: red; }</style>` for `append_style(":root { --x: red; }")`, and the emitted CSS text contains no `@layer` wrapper.

#### Scenario: Traced requirement 002 holds

- **WHEN** HTML is generated after `append_style(":root { --x: red; }")`
- **THEN** every stated pass criterion SHALL hold with exact string equality

### Requirement: reactive DOM update verification [TEST-APPSTYLE-003]

- **Traces**: `REQ-APPSTYLE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; signal-triggered computed CSS update, fake-DOM `textContent` sync
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after the appended computed's source signal is set, the matching `<style data-webcompy-dynamic>` element's text content equals the new CSS string, observed through a fake DOM port with no browser.

#### Scenario: Traced requirement 003 holds

- **WHEN** a signal read by an appended `Computed[str]` is set to a new value
- **THEN** every stated pass criterion SHALL hold with exact string equality

### Requirement: subscription teardown verification [TEST-APPSTYLE-004]

- **Traces**: `REQ-APPSTYLE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; post-disposal zero active consumers, post-disposal signal write no-op
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after render-context disposal, the appended computed has zero active consumers, and setting its source signal afterwards performs no style-element write.

#### Scenario: Traced requirement 004 holds

- **WHEN** the render context owning an appended reactive style is disposed and its source signal is then set
- **THEN** every stated pass criterion SHALL hold with exact count equality

### Requirement: reactive_style helper verification [TEST-APPSTYLE-005]

- **Traces**: `REQ-APPSTYLE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; mixed `Signal`/string var mapping, empty mapping `""`, signal-driven re-evaluation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `reactive_style(":root", {"--color-accent": Signal("#0969da"), "--color-bg": "white"}).value` equals `":root {\n  --color-accent: #0969da;\n  --color-bg: white;\n}"`; an empty mapping yields `""`; setting the signal re-evaluates the computed.

#### Scenario: Traced requirement 005 holds

- **WHEN** `reactive_style` is built from signal, plain-string, and empty mappings and the signal is set
- **THEN** every stated pass criterion SHALL hold with exact string equality

### Requirement: reactive_block helper verification [TEST-APPSTYLE-006]

- **Traces**: `REQ-APPSTYLE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Computed` content block formatting, signal-change verbatim re-evaluation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `reactive_block("body", Computed(lambda: f"color: {fg.value};")).value` equals `"body {\ncolor: <current fg value>;\n}"`, and changing `fg` changes the computed value to the new content verbatim.

#### Scenario: Traced requirement 006 holds

- **WHEN** `reactive_block` is built from a computed content and the source signal changes
- **THEN** every stated pass criterion SHALL hold with exact string equality

### Requirement: PrePaintStyle declaration verification [TEST-APPSTYLE-007]

- **Traces**: `REQ-APPSTYLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `PrePaintStyle` immutability, invalid `storage` `ValueError`, missing `default` `ValueError`, `webcompy.app` exports
- **Pass-Criteria**: SHALL hold: `pre_paint_vars(key="k", storage="local_storage", default="a", variants={"a": {"--x": "1"}, "b": {"--x": "2"}})` returns an immutable `PrePaintStyle` with one `:root` rule per variant; invalid `storage` or unknown `default` raises `ValueError`.

#### Scenario: Traced requirement 007 holds

- **WHEN** a pre-paint spec is declared with valid and invalid arguments and the three symbols are imported from `webcompy.app`
- **THEN** every stated pass criterion SHALL hold with exact value and exception-type equality
- **AND** All three symbols import from `webcompy.app`.

### Requirement: pre-paint manifest verification [TEST-APPSTYLE-008]

- **Traces**: `REQ-APPSTYLE-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; `#wc-pre-paint` + sync script placement, known `localStorage` pre-paint swap, unknown stored-value ignore, cookie-backed SSR parity
- **Pass-Criteria**: SHALL hold: HTML has the `#wc-pre-paint` JSON manifest followed by a synchronous `pre-paint.js` script element before stylesheet links.

#### Scenario: Traced requirement 008 holds

- **WHEN** HTML is generated for registered pre-paint styles and loaded in a real browser with known, unknown, and cookie-matched stored variants
- **THEN** every stated pass criterion SHALL hold with exact string and ordering equality
- **AND** In a real browser the stored `localStorage` variant applies before first paint, an unknown value leaves it unchanged, `data-webcompy-ssr-variant` is retained, and cookie-matched server CSS matches.

### Requirement: use_pre_paint_style signal verification [TEST-APPSTYLE-009]

- **Traces**: `REQ-APPSTYLE-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid signal lookup + write persistence, `TypeError`/`LookupError` guards, hydration mismatch deferral without duplicate storage write
- **Pass-Criteria**: SHALL hold: `use_pre_paint_style(spec)` returns the registered signal (`TypeError` for non-`PrePaintStyle`, `LookupError` if unregistered); setting a known variant persists it and updates the style element.

#### Scenario: Traced requirement 009 holds

- **WHEN** the signal is resolved, set to a known variant, and read during and after hydration with a mismatched stored variant
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** Hydrating static `"comfortable"` HTML while storage holds `"compact"` reads `"comfortable"` until hydration closes, then `"compact"` with no new storage write.
