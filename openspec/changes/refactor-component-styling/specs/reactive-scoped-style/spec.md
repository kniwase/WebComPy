## REMOVED Requirements

### Requirement: A function shall produce a reactive scoped style from a callable [REQ-SCOPEDCSS-001]
**Reason**: Abolished in favor of `webcompy.css` and reactive inline CSS custom properties (`REQ-CSSSTYLE-008`).
**Migration**: Use `StyleSheet` rules referencing `var(--custom-prop)` with `style={"--custom-prop": signal}`.

### Requirement: Reactive styles shall be registered via ComponentContext [REQ-SCOPEDCSS-002]
**Reason**: Abolished with `reactive_scoped_style`.
**Migration**: Remove `context.register_reactive_style` calls and bind reactive CSS custom properties directly on elements.

### Requirement: Multiple reactive styles per component shall be allowed [REQ-SCOPEDCSS-003]
**Reason**: Abolished with `reactive_scoped_style`.
**Migration**: Bind multiple CSS custom properties in element `style={...}` mappings.

### Requirement: Reactive styles shall coexist with the static scoped_style API [REQ-SCOPEDCSS-004]
**Reason**: Both `scoped_style` and `reactive_scoped_style` are abolished.
**Migration**: Use `StyleSheet` with reactive inline CSS custom properties.

### Requirement: Reactive styles shall update the DOM on signal change [REQ-SCOPEDCSS-005]
**Reason**: Replaced by `REQ-CSSSTYLE-008`.
**Migration**: Bind signals to `--*` custom properties in `style={...}`.

### Requirement: Reactive style subscriptions shall be disposed with the component [REQ-SCOPEDCSS-006]
**Reason**: Abolished with `reactive_scoped_style`; element inline style bindings follow standard element disposal.
**Migration**: Use reactive `style={...}` bindings on elements.

### Requirement: Reactive styles shall be renderable during SSR [REQ-SCOPEDCSS-007]
**Reason**: Replaced by `REQ-CSSSTYLE-007` and `REQ-CSSSTYLE-008`.
**Migration**: Use `StyleSheet` and reactive inline `style={...}` bindings.

### Requirement: Reactive style functions shall be synchronous [REQ-SCOPEDCSS-008]
**Reason**: Abolished with `reactive_scoped_style`.
**Migration**: Compute CSS custom property values in synchronous `Computed[str]` values.

### Requirement: Reactive scoping shall be identical to static scoping [REQ-SCOPEDCSS-009]
**Reason**: Attribute-based scoping (`webcompy-cid-*`) is abolished.
**Migration**: Use hashed class names from `webcompy.css.StyleSheet`.

### Requirement: Reactive scoped styles shall support `:host` for named components [REQ-SCOPEDCSS-010]
**Reason**: Abolished with `scoped_style`.
**Migration**: Attach root classes with `@define_component(cls=...)`.

### Requirement: Reactive scoped style shall reject unsupported `:host` forms [REQ-SCOPEDCSS-011]
**Reason**: Abolished with `scoped_style`.
**Migration**: Use standard selectors inside `StyleSheet` or `css.raw()`.

### Requirement: Static scoped CSS shall be injected per component, idempotently, on every live render [REQ-SCOPEDCSS-012]
**Reason**: Replaced by per-`RenderContext` Critical CSS collection (`REQ-CSSSTYLE-007`).
**Migration**: Use `webcompy.css` (`css()`, `StyleSheet`, `GlobalStyleSheet`).

### Requirement: Prerendered generation shall pre-resolve lazy routes and register every generator in every render context [REQ-SCOPEDCSS-013]
**Reason**: Obsolete once Critical CSS is collected per `RenderContext` (`REQ-CSSSTYLE-007`).
**Migration**: Rely on per-`RenderContext` Critical CSS collection during SSR/prerender.

### Requirement: The app shall expose scoped styles as a cid-to-CSS dict verifiable in server responses [REQ-SCOPEDCSS-014]
**Reason**: Abolished with `scoped_style` and `webcompy-cid-*`.
**Migration**: Inspect `<style data-webcompy-css>` emitted per `RenderContext`.
