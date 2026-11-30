# Spec Delta

## MODIFIED Requirements

### Requirement: HeadElement SHALL manage head content as VDOM children

A `HeadElement` class SHALL represent the `<head>` element as a VDOM node. The class SHALL receive a `HeadPropsStore` for reactive title and meta access. In the browser, `HeadElement._render()` SHALL inject `<style id="webcompy-scoped-styles">` and per-component `<style data-webcompy-cid="...">` elements into `document.head`, and SHALL skip overwriting an existing `<style data-webcompy-dynamic>` element's `textContent` when its text already equals the resolved CSS. In SSG, head HTML generation SHALL be split into two methods: `HeadElement.get_head_content_html()` SHALL produce HTML strings for title, meta, the `*[hidden]` utility style, dynamic style, declarative pre-paint style resolver and `pre_paint` scripts, and link elements (with pre-paint scripts placed after dynamic styles and before `<link>` elements); `HeadElement.get_scoped_styles_html()` SHALL produce HTML strings for per-component scoped style elements (`<style data-webcompy-cid="...">` and `<style data-webcompy-cid-rx="...">`). The split allows the SSG assembler to emit scoped styles after the framework stylesheet link that declares the cascade layer order (see `openspec/specs/css-architecture/spec.md`).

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

## ADDED Requirements

### Requirement: append_script SHALL support pre_paint placement

`WebComPyApp.append_script`, `RenderContext.append_script`, `AppDocumentRoot.append_script`, and `HeadElement.append_script` SHALL accept a `pre_paint: bool = False` keyword argument. Scripts registered with `pre_paint=True` SHALL be emitted synchronously in the `<head>` pre-paint slot before stylesheets.

#### Scenario: Registering a pre-paint script via app.append_script
- **WHEN** a developer calls `app.append_script({"type": "text/javascript"}, "window.__early = 1;", pre_paint=True)`
- **THEN** `generate_html()` SHALL place that `<script>` inside `<head>` after dynamic `<style>` elements and before any `<link rel="stylesheet">` tag
- **AND** deferred `app.append_script(..., pre_paint=True)` calls prior to render-context creation SHALL preserve `pre_paint=True`
