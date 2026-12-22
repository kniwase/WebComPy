# Head VDOM

## Purpose

WebComPy's document head management shall use a VDOM (Virtual DOM) approach instead of imperative `AppDocumentRoot` methods. A `HeadElement` VDOM class shall manage the `<head>` element's children declaratively, providing uniform rendering for both SSG (HTML string generation) and browser runtime (DOM manipulation). This replaces the split where SSG code manually constructs HTML fragments from head properties while browser code imperatively modifies the DOM.

## Requirements

### Requirement: HeadElement SHALL manage head content as VDOM children

A `HeadElement` class SHALL represent the `<head>` element as a VDOM node. The class SHALL receive a `HeadPropsStore` for reactive title and meta access. In the browser, `HeadElement._render()` SHALL inject `<style id="webcompy-scoped-styles">` and per-component `<style data-webcompy-cid="...">` elements into `document.head`, and SHALL skip overwriting an existing `<style data-webcompy-dynamic>` element's `textContent` when its text already equals the resolved CSS. In SSG, head HTML generation SHALL be split into two methods: `HeadElement.get_head_content_html()` SHALL produce HTML strings for title, meta, the `*[hidden]` utility style, dynamic style, declarative pre-paint style resolver and `pre_paint` scripts, and link elements (with pre-paint scripts placed after dynamic styles and before `<link>` elements); `HeadElement.get_scoped_styles_html()` SHALL produce HTML strings for per-component scoped style elements (`<style data-webcompy-cid="...">` and `<style data-webcompy-cid-rx="...">`). The split allows the SSG assembler to emit scoped styles after the framework stylesheet link that declares the cascade layer order (see `openspec/specs/css-architecture-invariants/spec.md`).

#### Scenario: Initial head rendering in browser
- **WHEN** a `HeadElement` is first rendered in browser environment
- **THEN** it SHALL inject a `<style id="webcompy-scoped-styles">` element with `*[hidden]{display:none}` into `document.head`
- **AND** it SHALL inject `<style data-webcompy-cid="...">` elements for each registered component with scoped CSS
- **AND** it SHALL NOT duplicate elements that already exist from SSR

#### Scenario: SSG head rendering
- **WHEN** `generate_html()` renders a page during SSG
- **THEN** `HeadElement.get_head_content_html()` SHALL produce the inner `<head>` HTML string content for `<title>`, `<meta>`, the `*[hidden]` utility `<style>`, dynamic `<style>`, declarative pre-paint scripts, and `<link>` elements as appropriate
- **AND** `HeadElement.get_scoped_styles_html()` SHALL produce the per-component scoped `<style>` elements
- **AND** `<base>`, framework stylesheet `<link>` elements, core `<link>`, `<script>` (pyscript), regular plugin scripts, and the final placement of scoped styles SHALL remain the responsibility of `_html.py`
- **AND** the SSG code SHALL NOT need to manually construct title, meta, style, or app link HTML fragments

#### Scenario: Pre-paint scripts precede link elements in head HTML
- **WHEN** `HeadElement` has dynamic styles, pre-paint scripts, and `<link>` elements
- **THEN** `HeadElement.get_head_content_html()` SHALL emit dynamic `<style>` elements before the pre-paint scripts, and SHALL emit all pre-paint scripts before any `<link>` element

#### Scenario: Dynamic style rendering skips redundant textContent writes
- **WHEN** `HeadElement._render()` runs in the browser and an existing `<style data-webcompy-dynamic="0">` already has `textContent` matching the resolved style value
- **THEN** `HeadElement._render()` SHALL NOT reassign `existing.textContent`

#### Scenario: Reactive title update in browser
- **WHEN** a component calls `context.set_title("New Title")`
- **THEN** the `HeadPropsStore.title` reactive value SHALL update
- **AND** `HeadElement` SHALL detect the change during re-render
- **AND** `document.title` SHALL be updated accordingly

### Requirement: HeadElement SHALL replace imperative head methods on AppDocumentRoot

`AppDocumentRoot` SHALL delegate head management to `HeadElement`. The imperative methods `set_title`, `set_meta`, `append_link`, `append_script`, `set_head`, `update_head` on `AppDocumentRoot` SHALL be replaced with `HeadElement`-based equivalents.

#### Scenario: Setting head via app
- **WHEN** a developer calls `app.set_head({"title": "My App", "meta": {...}, "link": [...]})`
- **THEN** the head configuration SHALL be passed to `HeadElement`
- **AND** subsequent rendering SHALL reflect the configured head content

#### Scenario: Appending a link
- **WHEN** a developer calls `app.append_link({"rel": "stylesheet", "href": "..."})`
- **THEN** the link SHALL be added to `HeadElement`'s children
- **AND** on next render, the link element SHALL appear in the DOM (browser) or HTML output (SSG)

### Requirement: Scoped CSS style elements SHALL be children of HeadElement

Per-component `<style data-webcompy-cid="...">` elements SHALL be managed as children of `HeadElement`, rather than being injected imperatively. `_reconcile_scoped_styles()` SHALL be integrated into `HeadElement`'s render lifecycle.

#### Scenario: HeadElement manages scoped styles
- **WHEN** a new component is registered in `ComponentStore`
- **AND** `HeadElement` renders
- **THEN** any missing `<style data-webcompy-cid="...">` elements SHALL be added
- **AND** existing elements SHALL NOT be duplicated

### Requirement: HeadElement SHALL handle plugin-provided head content

Plugin `WebComPyPlugin` instances that contribute head scripts or styles SHALL be represented as children of `HeadElement`.

#### Scenario: Plugin head scripts
- **WHEN** a plugin contributes a script via `plugin_scripts`
- **THEN** the script SHALL be included as a `<script>` child of `HeadElement`
- **AND** it SHALL appear in both SSG output and browser DOM

### Requirement: HeadElement SHALL support html_attrs management

`AppDocumentRoot` currently provides `set_html_attr`/`remove_html_attr`/`html_attrs` for managing `<html>` element attributes. This SHALL be integrated into `HeadElement` as html-level attribute management, since `<html>` is the sibling container for `<head>`.

#### Scenario: Setting html lang attribute
- **WHEN** a developer sets `app.set_html_attr("lang", "ja")`
- **THEN** the `<html>` element SHALL have `lang="ja"` in both SSG output and browser DOM

### Requirement: HeadElement SHALL support testing via FakeBrowserDOMPort

HeadElement's browser-path `_render()` method SHALL be testable without a real browser by using `FakeBrowserDOMPort` with an internal document tree. The extended `FakeBrowserDOMPort` SHALL support `query_selector("head")` returning a `FakeDOMNode`, enabling HeadElement to append `<style>` elements as children of the head node.

#### Scenario: Testing HeadElement browser path with FakeBrowserDOMPort
- **WHEN** a test creates a `FakeBrowserDOMPort` with internal document tree
- **AND** registers it in a DI scope
- **AND** registers component generators with `scoped_style` in `ComponentStore`
- **AND** calls `HeadElement._render()` within the scope
- **THEN** the internal `_head` node SHALL contain `<style id="webcompy-scoped-styles">*[hidden]{display:none}</style>`
- **AND** SHALL contain `<style data-webcompy-cid="...">` for each component with scoped CSS

#### Scenario: Idempotent HeadElement rendering via FakeBrowserDOMPort
- **WHEN** `HeadElement._render()` is called a second time with the same scope
- **THEN** no duplicate `<style>` elements SHALL be added to the internal head node
- **AND** the count of `<style>` children SHALL remain unchanged

### Requirement: append_script SHALL support pre_paint placement

`WebComPyApp.append_script`, `RenderContext.append_script`, `AppDocumentRoot.append_script`, and `HeadElement.append_script` SHALL accept a `pre_paint: bool = False` keyword argument. Scripts registered with `pre_paint=True` SHALL be emitted synchronously in the `<head>` pre-paint slot before stylesheets.

#### Scenario: Registering a pre-paint script via app.append_script
- **WHEN** a developer calls `app.append_script({"type": "text/javascript"}, "window.__early = 1;", pre_paint=True)`
- **THEN** `generate_html()` SHALL place that `<script>` inside `<head>` after dynamic `<style>` elements and before any `<link rel="stylesheet">` tag
- **AND** deferred `app.append_script(..., pre_paint=True)` calls prior to render-context creation SHALL preserve `pre_paint=True`
