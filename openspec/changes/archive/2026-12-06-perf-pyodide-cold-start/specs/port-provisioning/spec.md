# Spec Delta

## ADDED Requirements

### Requirement: Optional render-context ports shall instantiate lazily on first injection

`BrowserRenderContext._register_ports()` and `ServerRenderContext._register_ports()` MAY register non-boot-critical ports into `DIScope` using callable factories that import and instantiate the port once on first `inject()`. On the browser, optional ports (`MARKDOWN_PORT_KEY`, realtime, transition, media-query, custom-element, cookie, resource, and deferred `FETCH_PORT_KEY` when hydration `fetches` is empty) SHALL defer construction until first use while preserving `PluginManager.init_render_context()` overrides.

#### Scenario: Static browser startup skips importing unused optional port implementations
- **WHEN** a `BrowserRenderContext` initializes for an application without Markdown (`MARKDOWN_PORT_KEY`), WebSocket (`WEBSOCKET_PORT_KEY`), EventSource (`EVENT_SOURCE_PORT_KEY`), Transition (`TRANSITION_PORT_KEY`), MediaQuery (`MEDIA_QUERY_PORT_KEY`), CustomElement (`CUSTOM_ELEMENT_PORT_KEY`), cookies (`COOKIE_PORT_KEY`), external resources (`RESOURCE_PORT_KEY`), or hydrated fetches
- **THEN** unused optional port modules (`DefaultMarkdownParser`, `BrowserWebSocketPort`, `BrowserEventSourcePort`, `BrowserTransitionPort`, `BrowserFetchPort`, etc.) SHALL NOT be imported or instantiated during `RenderContext.__init__`

#### Scenario: Lazy port instantiates once and caches on first inject
- **WHEN** application or framework code resolves a lazily registered port key such as `inject(WEBSOCKET_PORT_KEY)` multiple times within the same `RenderContext`
- **THEN** the provider factory SHALL import and instantiate the port on the first `inject()` call
- **AND** subsequent `inject()` calls on that `RenderContext` SHALL return the exact same cached port instance

#### Scenario: Plugin overrides take precedence over lazy port providers
- **WHEN** a plugin registers a custom port implementation for a port key during `PluginManager.init_render_context()` after `_register_ports()`
- **THEN** `inject()` SHALL return the plugin-supplied port instance without invoking the replaced lazy factory
