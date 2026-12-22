# Spec Delta

## ADDED Requirements

### Requirement: app.append_style shall accept a string or Computed[str] [REQ-APPSTYLE-001]

- **Boundary**: `api`

`WebComPyApp.append_style(content)` SHALL accept a `str`, a `Computed[str]`, or a `PrePaintStyle` and SHALL emit one `<style data-webcompy-dynamic="{id}">` element in `<head>` per call, with `{id}` the 0-based position in the styles list. Registering an equal `PrePaintStyle` again SHALL NOT add a second element.

#### Scenario: [API] Registering a static string

- **WHEN** a developer calls `app.append_style(".my-class { color: red; }")` at app setup
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">.my-class { color: red; }</style>` in `<head>`
- **AND** the element SHALL NOT be re-rendered unless `append_style` is called again

#### Scenario: [API] Registering a Computed[str]

- **WHEN** a developer calls `app.append_style(computed_str)` at app setup
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">{computed_str.value}</style>` in `<head>` with the current value
- **AND** when the underlying signals change, the framework SHALL update the element's `textContent` to the new computed value

#### Scenario: [API] Registering multiple styles

- **WHEN** a developer calls `app.append_style` three times with different content
- **THEN** three `<style data-webcompy-dynamic>` elements SHALL be emitted, with `id` values `0`, `1`, `2`
- **AND** updates to one SHALL NOT affect the others

#### Scenario: [API] Registering a PrePaintStyle

- **WHEN** a developer calls `app.append_style(spec)` with a `PrePaintStyle` instance
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">` containing the CSS for the server-resolved initial variant
- **AND** the framework SHALL include the entry in the `#wc-pre-paint` manifest when at least one pre-paint style is registered

### Requirement: Dynamic styles are emitted unlayered [REQ-APPSTYLE-002]

- **Boundary**: `contract`

The framework SHALL emit each `<style data-webcompy-dynamic="{id}">` element with the supplied CSS as its text content and SHALL NOT wrap it in an `@layer` rule, so dynamic styles take precedence over layered framework CSS in the cascade.

#### Scenario: [Contract] Rendered style is unlayered

- **WHEN** `app.append_style(":root { --x: red; }")` is called
- **THEN** the emitted `<style data-webcompy-dynamic="0">` element SHALL contain `:root { --x: red; }` directly, with no surrounding `@layer` wrapper

### Requirement: Reactive styles shall update the DOM on computed change [REQ-APPSTYLE-003]

- **Boundary**: `end-user`

When a signal read by a `Computed[str]` registered via `app.append_style` changes, the framework SHALL synchronously set the matching `<style data-webcompy-dynamic="{id}">` element's text content to the new CSS value.

#### Scenario: [EndUser] Computed change updates the style

- **WHEN** a signal read inside the `Computed` is set to a new value
- **THEN** the matching `<style data-webcompy-dynamic>` element's `textContent` SHALL reflect the new CSS
- **AND** the document's computed styles SHALL update accordingly

### Requirement: App-level style subscriptions shall be disposed on teardown [REQ-APPSTYLE-004]

- **Boundary**: `contract`

The framework SHALL dispose every app-level style subscription registered for a reactive or pre-paint style when head cleanup runs, such as on app disposal or render-context disposal, leaving no active subscription.

#### Scenario: [Contract] Cleanup disposes subscriptions

- **WHEN** the app's render context is disposed
- **THEN** all `app.append_style` subscriptions SHALL be disposed
- **AND** subsequent signal changes SHALL NOT write to any `<style>` element

### Requirement: reactive_style helper shall build a Computed[str] from a var mapping [REQ-APPSTYLE-005]

- **Boundary**: `api`

The framework SHALL provide `reactive_style(selector, vars)` returning a `Computed[str]` whose CSS is `{selector} { {name}: {value}; ... }`. Each value SHALL be a `str`, a `SignalBase[str]`, or a callable returning `str`; an empty mapping SHALL produce an empty string.

#### Scenario: [API] Building a reactive style from a dict

- **WHEN** a developer passes `reactive_style(":root", {"--color-accent": Signal("#0969da"), "--color-bg": "white"})` to `app.append_style`
- **THEN** the returned `Computed[str]` SHALL produce `":root {\n  --color-accent: #0969da;\n  --color-bg: white;\n}"`
- **AND** when the signal is set to a new value, the computed SHALL re-evaluate

### Requirement: reactive_block helper shall build a Computed[str] from a content string [REQ-APPSTYLE-006]

- **Boundary**: `api`

The framework SHALL provide `reactive_block(selector, content)` returning a `Computed[str]` whose CSS is `{selector} { {content} }`. `content` SHALL be a `str`, a `SignalBase[str]`, a `Computed[str]`, or a callable returning `str`, and its resolved value SHALL be inserted verbatim.

#### Scenario: [API] Building a reactive block

- **WHEN** a developer passes `reactive_block("body", Computed(lambda: f"color: {fg.value};"))` to `app.append_style`
- **THEN** the returned `Computed[str]` SHALL produce `"body {\ncolor: <current fg value>;\n}"`
- **AND** changes to `fg` SHALL trigger re-evaluation

### Requirement: PrePaintStyle and pre_paint_vars shall declare persisted style variants in Python [REQ-APPSTYLE-007]

- **Boundary**: `api`

The framework SHALL provide an immutable `PrePaintStyle` and a `pre_paint_vars()` helper mapping a storage backend (`"cookie"`, `"local_storage"`, or `"session_storage"`), a key, a default variant, and a non-empty `variants` mapping. `PrePaintStyle`, `pre_paint_vars`, and `use_pre_paint_style` SHALL be importable from `webcompy.app`.

#### Scenario: [API] Creating a PrePaintStyle with pre_paint_vars

- **WHEN** a developer calls `pre_paint_vars(key="ui-density", storage="local_storage", default="comfortable", variants={"comfortable": {"--row-py": "0.75rem"}, "compact": {"--row-py": "0.35rem"}})`
- **THEN** it SHALL return an immutable `PrePaintStyle` whose `variants` map each variant name to a formatted CSS rule for `:root` (or the configured `selector`)
- **AND** invalid `storage` values or a `default` missing from `variants` SHALL raise `ValueError`

#### Scenario: [API] Re-exporting from webcompy.app

- **WHEN** a developer imports `PrePaintStyle`, `pre_paint_vars`, and `use_pre_paint_style` from `webcompy.app`
- **THEN** all three imports SHALL succeed and denote the documented public types and helper

### Requirement: PrePaintStyle shall emit a data-driven pre-paint resolver without user JavaScript [REQ-APPSTYLE-008]

- **Boundary**: `contract`

When one or more `PrePaintStyle` entries are registered, HTML generation SHALL emit `<script type="application/json" id="wc-pre-paint">` holding a JSON array with one `{i, k, s, ci, v}` entry per style, followed by a synchronous `pre-paint.js` script element with no `defer`, `async`, or `type="module"`, before stylesheet links. No user-supplied expression SHALL be evaluated.

#### Scenario: [Contract] LocalStorage variant applies before first paint

- **WHEN** a static page with a `PrePaintStyle(storage="local_storage", key="ui-density", ...)` is loaded while `localStorage["ui-density"]` holds `"\"compact\""`
- **THEN** the pre-paint script SHALL update the matching `<style data-webcompy-dynamic="{idx}">` element to the `"compact"` CSS before external stylesheets or the main bundle execute
- **AND** the element SHALL retain `data-webcompy-ssr-variant="comfortable"` identifying the server-rendered variant

#### Scenario: [Contract] Unknown stored values are ignored

- **WHEN** the browser storage key contains a value not present in `variants`
- **THEN** the pre-paint script SHALL leave the server-rendered CSS unmodified

#### Scenario: [Contract] Server-side rendering resolves cookie-backed PrePaintStyle

- **WHEN** a server-rendering request carries a cookie matching a `PrePaintStyle(storage="cookie", ...)` variant
- **THEN** the server SHALL render `<style data-webcompy-dynamic="{idx}">` with that variant's CSS directly
- **AND** the pre-paint script SHALL NOT change the element's text content

### Requirement: use_pre_paint_style shall provide a hydration-safe persistent Signal in BrowserRenderContext [REQ-APPSTYLE-009]

- **Boundary**: `api`

`use_pre_paint_style(spec)` SHALL return the per-render-context `Signal[str]` for a `PrePaintStyle` registered via `append_style`, raising `TypeError` for a non-`PrePaintStyle` and `LookupError` when unregistered. Setting the signal SHALL persist the value only when it names a known variant.

#### Scenario: [API] Updating the signal persists to browser storage and updates CSS

- **WHEN** a component sets `use_pre_paint_style(spec).value = "compact"` in the browser
- **THEN** the new value SHALL be persisted to the configured storage (`cookie`, `localStorage`, or `sessionStorage`)
- **AND** the corresponding `<style data-webcompy-dynamic="{idx}">` element SHALL update to the `"compact"` CSS

#### Scenario: [API] Hydration mismatch avoided when static HTML differs from stored variant

- **WHEN** a statically exported page rendered with `"comfortable"` hydrates while browser storage holds `"compact"`
- **THEN** `use_pre_paint_style(spec).value` SHALL read `"comfortable"` during hydration so bound controls match the static DOM
- **AND** after hydration closes, the signal SHALL update to `"compact"` without writing storage again

## REMOVED Requirements

### Requirement: app.append_style shall accept a string or Computed[str]
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-001` with a Boundary declaration, scenario prefixes, and the `PrePaintStyle` registration path stated explicitly.
**Migration**: See `REQ-APPSTYLE-001` in ADDED Requirements above.

### Requirement: Dynamic styles are emitted unlayered
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-002` with a Boundary declaration and scenario prefix.
**Migration**: See `REQ-APPSTYLE-002` in ADDED Requirements above.

### Requirement: Reactive styles shall update the DOM on computed change
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-003` with a Boundary declaration and scenario prefix.
**Migration**: See `REQ-APPSTYLE-003` in ADDED Requirements above.

### Requirement: App-level style subscriptions shall be disposed on teardown
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-004` with a Boundary declaration and public-concept wording (no internal subscription class name).
**Migration**: See `REQ-APPSTYLE-004` in ADDED Requirements above.

### Requirement: reactive_style helper shall build a Computed[str] from a var mapping
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-005` with a Boundary declaration, the verified `vars` parameter name, and the empty-mapping result.
**Migration**: See `REQ-APPSTYLE-005` in ADDED Requirements above.

### Requirement: reactive_block helper shall build a Computed[str] from a content string
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-006` with a Boundary declaration and scenario prefix.
**Migration**: See `REQ-APPSTYLE-006` in ADDED Requirements above.

### Requirement: PrePaintStyle and pre_paint_vars shall declare persisted style variants in Python
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-007` with a Boundary declaration, scenario prefixes, and import wording without a source path.
**Migration**: See `REQ-APPSTYLE-007` in ADDED Requirements above.

### Requirement: PrePaintStyle shall emit a data-driven pre-paint resolver without user JavaScript
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-008` with a Boundary declaration, the manifest entry contract, and verified emission wording covering external and inlined single-file delivery.
**Migration**: See `REQ-APPSTYLE-008` in ADDED Requirements above.

### Requirement: use_pre_paint_style shall provide a hydration-safe persistent Signal in BrowserRenderContext
**Reason**: Replaced by the refreshed `REQ-APPSTYLE-009` with a Boundary declaration, scenario prefixes, and public storage wording without internal port keys.
**Migration**: See `REQ-APPSTYLE-009` in ADDED Requirements above.
