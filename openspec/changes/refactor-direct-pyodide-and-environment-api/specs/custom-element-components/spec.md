# Delta Specification: custom-element-components

## MODIFIED Requirements

### Requirement: Browser custom-element registration shall precede hydration
In live browser execution via `BrowserCustomElementPort` (`packages/webcompy/src/webcompy/ports/_browser/_custom_element.py`), WebComPy SHALL register known named component generators before beginning child hydration. When `globalThis.__webcompy_host__.defineCustomElement` is present, `ensure_defined()` SHALL delegate registration once to `defineCustomElement(name, observed_attributes, definition_key)` without `window.eval()` or a second `customElements.define()`, preserving `this.__webcompyBinding.notify` binding semantics (falling back to `window.eval()` only on uninjected plain PyScript pages). Incompatible definitions SHALL raise `WebComPyComponentException`; SSR/SSG SHALL skip registration.

#### Scenario: Hydrating a server-rendered named component
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration
- **THEN** WebComPy SHALL define or reuse `my-card` before `_hydrate_node()` adopts the component node
- **AND** the existing `<my-card>` node SHALL be adopted rather than replaced

#### Scenario: Hydrating a server-rendered named component in main-thread and hybrid worker modes
- **WHEN** the browser loads SSR markup containing `<my-card>` and `app.run()` starts hydration in the direct-Pyodide main-thread runtime with `globalThis.__webcompy_host__.defineCustomElement` present
- **THEN** WebComPy SHALL define or reuse `my-card` without `eval()` or `new Function()` and adopt the existing `<my-card>` node in place

#### Scenario: Registering a lazy named component
- **WHEN** a lazy component with a custom-element name resolves after the initial render
- **THEN** WebComPy SHALL register the custom element before creating or adopting its first DOM node
- **AND** subsequent renders SHALL use the registered element

#### Scenario: Rendering on the server
- **WHEN** a named component is rendered during SSR or SSG
- **THEN** no `customElements` or browser API SHALL be accessed
- **AND** the server output SHALL contain the custom-element tag and its serialized light-DOM children

#### Scenario: Registering a custom element component via host bridge without double registration
- **WHEN** `BrowserCustomElementPort.ensure_defined()` runs with `globalThis.__webcompy_host__.defineCustomElement` available
- **THEN** `_custom_element.py` delegates once to `defineCustomElement(name, observed_attributes, definition_key)`, skips calling `customElements.define()` from Python, and delivers lifecycle codes `1`, `2`, and `3` via `this.__webcompyBinding.notify` without `EvalError` or double-registration errors
