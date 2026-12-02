# Spec Delta

## ADDED Requirements

### Requirement: DOMPort shall provide an internal static-element bulk creation hook with fallback

`DOMPort` SHALL provide an internal `_create_static_element(tag, attrs, *, static_spec, belonging_component="") -> DOMNode | None` method defaulting to `None`, so existing or custom `DOMPort` implementations remain fully compatible without overriding it. When overridden by `BrowserDOMPort` (`ENVIRONMENT == "pyscript"`), elements carrying single plain-text children SHALL be created via `createElement(tag)` with `node.textContent = text`, whereas multi-node static subtrees SHALL reuse a per-instance bounded `OrderedDict` LRU cache (max entries bounded cleanly, skipping oversized templates above character caps) of `<template>` elements keyed by `(monotonic_spec_id, belonging_component)` and cloned in one call via `tpl.content.firstChild.cloneNode(True)` with root attributes applied on the cloned root and `webcompy-cid-{belonging_component}` present on non-`<br>` descendants. `ServerDOMPort` SHALL implement `_create_static_element` using `VirtualDOMNode` with lazy inner HTML attachment, and server-side Emscripten runtimes (`IS_EMSCRIPTEN == True`, `ENVIRONMENT == "other"`) SHALL resolve `ServerDOMPort` without touching browser DOM APIs.

#### Scenario: Custom DOMPort omitting override falls back safely
- **WHEN** an `Element` with a static subtree renders against a custom `DOMPort` subclass that does not override `_create_static_element()`
- **THEN** `_create_static_element()` SHALL return `None`
- **AND** the element layer SHALL fall back to standard child creation without error

#### Scenario: BrowserDOMPort caches `<template>` per port instance using monotonic spec ids
- **WHEN** `BrowserDOMPort._create_static_element()` renders two instances of the same multi-node static subtree (same `spec_id` and `belonging_component`)
- **THEN** only one `<template>` element SHALL be parsed and stored in that `BrowserDOMPort` instance's LRU cache (with zero module-level global cache state), and the second instance SHALL clone from the cached `<template>`
- **AND** if a cache or lexer reset allocates a new descriptor, its strictly higher monotonic `spec_id` SHALL prevent collisions with previously cached templates even if Python reuses memory addresses

#### Scenario: BrowserDOMPort creates single-text static elements directly via textContent
- **WHEN** `BrowserDOMPort._create_static_element()` renders an element with a single static text child
- **THEN** it SHALL create the element with `create_element(tag)` and assign `textContent` directly without allocating or parsing a `<template>` element

#### Scenario: Server-side Emscripten uses ServerDOMPort instead of BrowserDOMPort
- **WHEN** a server-side Emscripten runtime renders a static-subtree element (`IS_EMSCRIPTEN == True` and `ENVIRONMENT == "other"`)
- **THEN** `DOM_PORT_KEY` SHALL provide `ServerDOMPort` and `_create_static_element()` SHALL produce `VirtualDOMNode` instances without importing or invoking browser APIs
