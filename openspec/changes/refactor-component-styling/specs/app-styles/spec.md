## MODIFIED Requirements

### Requirement: app.append_style shall accept a string or Computed[str] [REQ-APPSTYLE-001]

- **Boundary**: `api`

`WebComPyApp.append_style(content)` SHALL accept `str`, `Computed[str]`, `PrePaintStyle`, or a `GlobalStyleSheet` subclass/instance (`TypeError` otherwise). `str`, `Computed[str]`, and `PrePaintStyle` emit `<style data-webcompy-dynamic="{id}">` unlayered with 0-based `{id}` (equal `PrePaintStyle` deduplicates). `GlobalStyleSheet` deduplicates on the app instance and emits into `@layer app` of each `RenderContext` rendered for that app.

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

- **WHEN** a developer calls `app.append_style(spec)` twice with equal `PrePaintStyle` instances
- **THEN** the framework SHALL emit one `<style data-webcompy-dynamic="0">` containing the server-resolved initial variant
- **AND** the framework SHALL include the entry in the `#wc-pre-paint` manifest when at least one pre-paint style is registered

#### Scenario: [API] Registering a GlobalStyleSheet

- **WHEN** a developer calls `app.append_style(AppGlobalStyles)` twice with a `GlobalStyleSheet` subclass or instance, then calls `app.append_style("body { margin: 0; }")`, and calls `app.append_style(123)`
- **THEN** the global rules SHALL emit once inside `@layer app` in the active `RenderContext` without consuming a `data-webcompy-dynamic` index slot (the string style receives `data-webcompy-dynamic="0"`), and `123` SHALL raise `TypeError`
