# app-styles Specification

## Purpose
App-level styles (`app.append_style`, `reactive_style`, and `reactive_block`) inject developer CSS into `<head>` as unlayered dynamic `<style>` elements, statically or reactively. Declarative pre-paint styles (`PrePaintStyle`, `pre_paint_vars`, and `use_pre_paint_style`) resolve a persisted variant synchronously before first paint without user JavaScript, via the `#wc-pre-paint` JSON manifest consumed by the synchronous pre-paint script.
Note: This spec is the source of truth for the dynamic-style contract; see
`openspec/specs/css-architecture-invariants/spec.md` for the `@layer` cascade order and
the rule that dynamic styles are intentionally unlayered.
## Requirements

### Requirement: app.append_style shall accept a string or Computed[str]

`WebComPyApp.append_style(content)` SHALL accept a plain string (static), a `Computed[str]` (reactive), or a `PrePaintStyle` (persisted pre-paint variants). The framework SHALL render the content into a single `<style data-webcompy-dynamic="{id}">` element inside `<head>`, where `{id}` is the 0-based position in the head element's styles list.

#### Scenario: Registering a static string
- **WHEN** a developer calls `app.append_style(".my-class { color: red; }")` at app setup
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">.my-class { color: red; }</style>` in `<head>`
- **AND** the element SHALL not be re-rendered unless `append_style` is called again

#### Scenario: Registering a Computed[str]
- **WHEN** a developer calls `app.append_style(computed_str)` at app setup
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">{computed_str.value}</style>` in `<head>` with the current value
- **AND** when the underlying signals change, the framework SHALL update the element's `textContent` to the new computed value

#### Scenario: Registering multiple styles
- **WHEN** a developer calls `app.append_style` three times with different content
- **THEN** three `<style data-webcompy-dynamic>` elements SHALL be emitted, with `id` values `0`, `1`, `2`
- **AND** updates to one SHALL NOT affect the others

#### Scenario: Registering a PrePaintStyle
- **WHEN** a developer calls `app.append_style(spec)` with a `PrePaintStyle` instance
- **THEN** the framework SHALL emit `<style data-webcompy-dynamic="0">` containing the CSS for the SSR-resolved initial variant
- **AND** the framework SHALL include the entry in the pre-paint resolver script when persistence is active

### Requirement: Dynamic styles are emitted unlayered

The framework SHALL emit `<style data-webcompy-dynamic="{id}">` elements whose textContent is the user-supplied content without an outer `@layer` wrapping. Emitting dynamic styles unlayered lets them win over any layered framework CSS in the cascade. Users who need to override unlayered application CSS can append `!important` to the relevant declarations.

#### Scenario: Rendered style is unlayered
- **WHEN** `app.append_style(":root { --x: red; }")` is called
- **THEN** the emitted `<style data-webcompy-dynamic="0">` element SHALL contain `:root { --x: red; }` directly (no surrounding `@layer webcompy-dynamic { ... }` wrapper)

### Requirement: Reactive styles shall update the DOM on computed change

When a `Computed[str]` registered via `app.append_style` changes, the framework SHALL update the matching `<style data-webcompy-dynamic="{id}">` element's `textContent` to the new value. The update SHALL be synchronous from the signal setter's perspective.

#### Scenario: Computed change updates the style
- **WHEN** a signal read inside the `Computed` is set to a new value
- **THEN** the matching `<style data-webcompy-dynamic>` element's `textContent` SHALL reflect the new CSS
- **AND** the document's computed styles SHALL update accordingly

### Requirement: App-level style subscriptions shall be disposed on teardown

The `CallbackConsumerNode` registered for each reactive style SHALL be disposed when the head element is cleaned up (e.g., app dispose, render context dispose). The framework SHALL NOT leave dangling subscriptions.

#### Scenario: Cleanup disposes subscriptions
- **WHEN** the app's render context is disposed
- **THEN** all `app.append_style` subscriptions SHALL be disposed
- **AND** subsequent signal changes SHALL NOT attempt to update non-existent `<style>` elements

### Requirement: reactive_style helper shall build a Computed[str] from a var mapping

The framework SHALL provide a `reactive_style(selector, vars_dict)` helper that returns a `Computed[str]`. The helper SHALL support plain strings, `SignalBase[str]`, and `Callable[[], str]` as values in `vars_dict`. The returned `Computed[str]` SHALL produce CSS of the form `{selector} { {name}: {value}; ... }`.

#### Scenario: Building a reactive style from a dict
- **WHEN** a developer writes:
  ```python
  app.append_style(reactive_style(":root", {
      "--color-accent": Signal("#0969da"),
      "--color-bg": "white",
  }))
  ```
- **THEN** the returned `Computed[str]` SHALL produce `":root {\n  --color-accent: #0969da;\n  --color-bg: white;\n}"`
- **AND** when the signal is set to a new value, the computed SHALL re-evaluate

### Requirement: reactive_block helper shall build a Computed[str] from a content string

The framework SHALL provide a `reactive_block(selector, content)` helper that returns a `Computed[str]`. `content` SHALL be a string, `SignalBase[str]`, or callable returning a string. The returned `Computed[str]` SHALL produce CSS of the form `{selector} { {content} }`.

#### Scenario: Building a reactive block
- **WHEN** a developer writes:
  ```python
  app.append_style(reactive_block("body", Computed(lambda: f"color: {fg.value};")))
  ```
- **THEN** the returned `Computed[str]` SHALL produce `"body {\ncolor: ...\n}"`
- **AND** changes to `fg` SHALL trigger re-evaluation

### Requirement: PrePaintStyle and pre_paint_vars shall declare persisted style variants in Python

The framework SHALL provide an immutable `PrePaintStyle` dataclass and a `pre_paint_vars()` helper in `webcompy.app.styles` (re-exported from `webcompy.app`) mapping a storage backend (`"cookie"`, `"local_storage"`, or `"session_storage"`), key, default variant, and finite `variants` CSS mapping without user JavaScript.

#### Scenario: Creating a PrePaintStyle with pre_paint_vars
- **WHEN** a developer calls `pre_paint_vars(key="ui-density", storage="local_storage", default="comfortable", variants={"comfortable": {"--row-py": "0.75rem"}, "compact": {"--row-py": "0.35rem"}})`
- **THEN** it SHALL return an immutable `PrePaintStyle` whose `variants` map each variant name to a formatted CSS rule for `:root` (or the configured `selector`)
- **AND** invalid `storage` values or a `default` missing from `variants` SHALL raise `ValueError`

#### Scenario: Re-exporting from webcompy.app
- **WHEN** a developer imports `PrePaintStyle`, `pre_paint_vars`, and `use_pre_paint_style` from `webcompy.app`
- **THEN** all three symbols SHALL resolve to the definitions in `webcompy.app.styles`

### Requirement: PrePaintStyle shall emit a data-driven pre-paint resolver without user JavaScript

When one or more active `PrePaintStyle` entries are registered, HTML generation SHALL emit `<script type="application/json" id="wc-pre-paint">` encoding a JSON lookup table of exact variant strings followed immediately by the synchronous external `<script src="/_webcompy-runtime/pre-paint.<hash>.js"></script>` tag (without `defer`, `async`, or `type="module"`). No inline executable `<script>` block or user-supplied expression evaluation SHALL be emitted, and unwrapping JSON-encoded storage values SHALL be supported.

#### Scenario: LocalStorage variant applies synchronously before First Paint
- **WHEN** a static page with a `PrePaintStyle(storage="local_storage", key="ui-density", ...)` is loaded while `localStorage["ui-density"]` holds `"\"compact\""`
- **THEN** `pre-paint.<hash>.js` SHALL read `#wc-pre-paint` and update the matching `<style data-webcompy-dynamic="{idx}">` element to the `"compact"` CSS before external stylesheets or `main.<hash>.js` execute
- **AND** the element SHALL retain `data-webcompy-ssr-variant="comfortable"` identifying the SSR-baked variant

#### Scenario: Unknown stored values are safely ignored
- **WHEN** the browser storage key contains an untrusted string not present in `variants` (e.g., CSS injection payload)
- **THEN** `pre-paint.<hash>.js` SHALL ignore the value and leave the SSR CSS unmodified

#### Scenario: Server-side rendering resolves cookie-backed PrePaintStyle
- **WHEN** an SSR request carries a cookie matching a `PrePaintStyle(storage="cookie", ...)` variant
- **THEN** the server SHALL render `<style data-webcompy-dynamic="{idx}">` with that variant's CSS directly and omit redundant client mutation

### Requirement: use_pre_paint_style shall provide a hydration-safe persistent Signal in BrowserRenderContext

`use_pre_paint_style(spec)` SHALL return a per-`RenderContext` `Signal[str]` bound to the registered `PrePaintStyle`, resolving cookie persistence through `COOKIE_PORT_KEY` and `"local_storage"` / `"session_storage"` persistence through `STORAGE_PORT_KEY` in `BrowserRenderContext` (`"browser-main"`). When hydrating static HTML whose `data-webcompy-ssr-variant` on `<style data-webcompy-dynamic="{idx}">` differs from the persisted client variant, it SHALL defer applying the stored variant until after hydration closes so bound UI controls incur zero mismatches.

#### Scenario: Updating the signal persists to browser storage and updates CSS
- **WHEN** a component sets `use_pre_paint_style(spec).value = "compact"` in the browser
- **THEN** the new value SHALL be persisted to the configured browser storage (`cookie`, `localStorage`, or `sessionStorage`) via `COOKIE_PORT_KEY` or `STORAGE_PORT_KEY`
- **AND** the corresponding `<style data-webcompy-dynamic="{idx}">` element SHALL update immediately

#### Scenario: Hydration mismatch avoided when static HTML differs from stored variant
- **WHEN** a statically exported page rendered with `"comfortable"` hydrates in `"browser-main"` mode while browser storage holds `"compact"`
- **THEN** `use_pre_paint_style(spec).value` SHALL read `"comfortable"` during hydration so bound UI controls match the static DOM
- **AND** immediately after hydration closes, the signal SHALL update to `"compact"` without writing storage again or emitting mismatch warnings
