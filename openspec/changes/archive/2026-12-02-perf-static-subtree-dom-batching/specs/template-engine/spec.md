# Spec Delta

## ADDED Requirements

### Requirement: Compile-time static template subtrees shall bind to hybrid static-subtree Elements

During template compilation, non-component `TemplateElement` subtrees whose descendants are purely static—containing no `{{ }}` interpolation holes, no `{% if %}` or `{% for %}` directives, no `@event` listeners, no `:ref` or `:bind` attributes, no hyphenated component tags, and no HTML5 parser boundary constructs (`<svg>`, `<math>`, `<template>`, `<noscript>`, `<textarea>`, `<keygen>`, `<table>` with direct `<tr>` children lacking `<thead>`/`<tbody>`/`<tfoot>`, or `<pre>`/`<listing>` whose initial text child starts with `\n` or `\r`)—SHALL be annotated at compile time with an immutable static-subtree descriptor (with monotonic spec identity) and its set of descendant tag names. At bind time, if a static-subtree element's descendant tag set does not intersect `ComponentStore.components` (checked in $O(1)$), binding SHALL produce a hybrid static-subtree `Element` without instantiating Python child elements, and single-text-child static elements SHALL carry direct text metadata enabling direct `textContent` assignment without `TextElement` allocation or `<template>` parsing. Single-child void/empty elements SHALL remain ordinary elements without static-subtree overhead.

#### Scenario: Nested static HTML template subtree skips child element allocation at bind time
- **WHEN** `render_template()` or `render_markdown()` binds a template fragment containing nested static tags such as `<p>Hello <strong>world</strong> and <code>x</code></p>`
- **AND** none of `strong` or `code` match registered components in `ComponentStore`
- **THEN** binding SHALL return a root `Element("p", ...)` carrying an unmaterialized static-subtree descriptor without eagerly instantiating inner `Element` or `TextElement` objects
- **AND** accessing `_children` later SHALL still produce `Element("strong", ...)` and `Element("code", ...)` parity

#### Scenario: Single-text static element skips TextElement allocation
- **WHEN** a template binds a static element with a single literal text child such as `<p>Plain text</p>`
- **THEN** binding SHALL represent the text content directly on the root `Element` without eagerly creating a `TextElement` instance
- **AND** SSR HTML, `textContent`, and lazy `._children` access SHALL match `<p>Plain text</p>` identically

#### Scenario: Registered non-hyphenated component inside subtree disables static collapsing
- **WHEN** a template contains `<div><badge>New</badge></div>` and `"badge"` is registered as a component in the active `ComponentStore`
- **THEN** binding SHALL detect the tag intersection with `ComponentStore.components` and bind children normally so the `Badge` component is invoked

#### Scenario: HTML5 parser boundary constructs bypass `<template>` batching for SSR/CSR parity
- **WHEN** a static template subtree is a `<table>` containing bare `<tr>` children without explicit `<tbody>`/`<thead>`/`<tfoot>`, or `<pre>\ncode</pre>`, `<listing>`, `<textarea>`, `<svg>`, `<math>`, `<template>`, `<noscript>`, or `<keygen>`
- **THEN** that boundary element SHALL bind through standard element construction (or batch only safe inner rows/children) so implicit `<tbody>` insertion, leading-newline stripping, or foreign-namespace parsing cannot diverge between SSR and CSR

#### Scenario: Empty elements bypass static-subtree descriptor
- **WHEN** a template binds a childless element such as `<hr>` or `<div class="spacer"></div>`
- **THEN** it SHALL bind directly via standard `Element` construction without static-subtree metadata
