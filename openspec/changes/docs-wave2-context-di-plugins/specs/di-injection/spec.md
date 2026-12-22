# Spec Delta

## ADDED Requirements

### Requirement: inject shall resolve values from the active DI scope [REQ-DI-001]

- **Boundary**: `api`

`inject(key)` SHALL resolve `key` from the closest scope on the active scope chain that provides it, delegating upward to parent scopes and the app-level scope. A nearer provider SHALL shadow every ancestor provider for the same key.

#### Scenario: [API] Injecting a value provided at the app level

- **WHEN** a developer calls `app.provide(ApiKey, "secret")` and a deeply nested component calls `inject(ApiKey)`
- **THEN** the component SHALL receive `"secret"`

#### Scenario: [API] Injecting a value provided at a parent component

- **WHEN** a parent component calls `provide(ThemeKey, dark_theme)` and a child component calls `inject(ThemeKey)`
- **THEN** the child SHALL receive `dark_theme`

#### Scenario: [API] Child scope shadows parent scope

- **WHEN** a parent provides `ThemeKey = "light"`, a child provides `ThemeKey = "dark"`, and a grandchild calls `inject(ThemeKey)`
- **THEN** the grandchild SHALL receive `"dark"`

### Requirement: inject shall raise InjectionError for unprovided keys [REQ-DI-002]

- **Boundary**: `api`

`inject(key)` SHALL raise `InjectionError` naming the key when no scope on the active chain provides it and no default was supplied, including when no active or app-level scope exists.

#### Scenario: [API] Injecting an unprovided key

- **WHEN** a developer calls `inject(NoSuchKey)` and no scope provides `NoSuchKey`
- **THEN** `InjectionError` SHALL be raised
- **AND** the error message SHALL include the key name or representation

#### Scenario: [API] Injecting with no active or app-level scope

- **WHEN** a developer calls `inject(SomeKey)` with no active scope and no app-level scope
- **THEN** `InjectionError` SHALL be raised

### Requirement: inject shall support optional default values [REQ-DI-003]

- **Boundary**: `api`

`inject(key, default=value)` SHALL return `value` instead of raising `InjectionError` when no provider exists. A supplied provider SHALL take precedence over the default in every case.

#### Scenario: [API] Injecting with None default

- **WHEN** a developer calls `inject(ApiKey, default=None)` and no scope provides `ApiKey`
- **THEN** `None` SHALL be returned with no exception raised

#### Scenario: [API] Injecting with a typed default

- **WHEN** a developer calls `inject(ConfigKey, default=default_config)` and no scope provides `ConfigKey`
- **THEN** `default_config` SHALL be returned

### Requirement: InjectionKey shall provide type-safe token keys [REQ-DI-004]

- **Boundary**: `api`

`InjectKey[T]` SHALL be an identity-based key whose type parameter is erased at runtime. Two keys with the same name SHALL be distinct keys, `repr(key)` SHALL include the name, and equality and hashing SHALL use identity.

#### Scenario: [API] InjectKey resolves a provided string value

- **WHEN** a developer creates `ApiKey = InjectKey[str]("api-key")`, provides `ApiKey = "secret"`, and calls `inject(ApiKey)`
- **THEN** `"secret"` SHALL be returned

#### Scenario: [API] InjectKey identity is unique even for equal names

- **WHEN** a developer creates `Key1 = InjectKey("name")` and `Key2 = InjectKey("name")`, provides a value for `Key2`, and calls `inject(Key1)`
- **THEN** `Key1` and `Key2` SHALL be distinct keys
- **AND** `inject(Key1)` SHALL NOT resolve the value provided for `Key2`

#### Scenario: [API] InjectKey repr includes its name

- **WHEN** a developer creates `Key = InjectKey("my-service")`
- **THEN** `repr(Key)` SHALL include `"my-service"`

### Requirement: Class-type keys shall resolve service instances [REQ-DI-005]

- **Boundary**: `api`

A class object SHALL be usable as a key with the same resolution and shadowing rules as `InjectKey`. A provided class value SHALL be returned as provided and SHALL NOT be invoked by resolution.

#### Scenario: [API] Providing and injecting a service class instance

- **WHEN** a developer calls `provide(RouterService, router_instance)` and later `inject(RouterService)`
- **THEN** `router_instance` SHALL be returned

#### Scenario: [API] Built-in type used as a class key

- **WHEN** a developer provides a value for the built-in type `str` and calls `inject(str)`
- **THEN** the provided value SHALL be returned
- **AND** with no provider for `str` and no default, `InjectionError` SHALL be raised

### Requirement: DI values shall be non-reactive by default [REQ-DI-006]

- **Boundary**: `api`

`provide` and `inject` SHALL transfer the provided object by reference without adding reactivity. Reassigning the provider's variable after providing SHALL NOT change references already injected; an injected signal object keeps its own read and write rules.

#### Scenario: [API] Injecting a signal object returns the same object

- **WHEN** a developer provides a signal object under `CountKey` and injects it as `count`
- **THEN** `count` SHALL be that same signal object
- **AND** reads and writes on `count` SHALL follow the signal's own rules

#### Scenario: [API] Injecting a plain value returns it unchanged

- **WHEN** a developer provides `MessageKey = "hello"`, injects `msg = inject(MessageKey)`, and reassigns the local `msg = "bye"`
- **THEN** `msg` SHALL first be `"hello"`
- **AND** a later inject of `MessageKey` SHALL still return `"hello"`

#### Scenario: [API] Reassigning the provider variable does not propagate

- **WHEN** a provider provides a signal object under `ThemeKey` and later reassigns its variable to a different signal object
- **THEN** injectors that already resolved `ThemeKey` SHALL still hold the original signal object

### Requirement: Worker RPC execution shall provide hierarchical worker and per-call DI scopes [REQ-DI-007]

- **Boundary**: `contract`

`WorkerServer` SHALL own a worker-lifetime `DIScope` (`server.di_scope`, optionally delegating to a supplied parent). Each unary, batch, or streaming call SHALL run in a child scope providing `contextlib.AsyncExitStack`, closed while that scope is active on completion, error, or cancellation, before the child scope is disposed.

#### Scenario: [Contract] Worker-lifetime and per-call providers resolve in a handler

- **WHEN** a provider is registered on `server.di_scope` or a supplied parent scope and a bound worker procedure calls `inject(ProviderKey)` and `inject(contextlib.AsyncExitStack)`
- **THEN** `inject(ProviderKey)` SHALL return the worker-lifetime or parent-provided value
- **AND** the stack SHALL be an active `AsyncExitStack` whose registered callbacks run before the per-call scope is disposed

#### Scenario: [Contract] Concurrent worker calls isolate per-call providers

- **WHEN** two concurrent worker procedures on one `WorkerServer` each call `provide(CallLocalKey, distinct_value)`
- **THEN** each call SHALL resolve its own `distinct_value`
- **AND** neither value SHALL persist on `server.di_scope` after that call completes

### Requirement: Server RPC execution SHALL provide hierarchical server, connection, and per-call DI scopes [REQ-DI-008]

- **Boundary**: `contract`

`webcompy_server` SHALL own one ASGI-app `server_scope` DIScope. HTTP unary and SSE requests, HTTP batch entries, and WebSocket calls, streams, and subscriptions SHALL each run in child per-call scopes providing `contextlib.AsyncExitStack`, closed while active on completion, error, or cancellation, then disposed with no retained child scopes.

#### Scenario: [Contract] Concurrent server calls isolate state and release scopes

- **WHEN** two concurrent server RPC calls against one ASGI application each provide a distinct `RequestUserKey` value and register an async cleanup callback on `inject(contextlib.AsyncExitStack)`
- **THEN** each call SHALL resolve the shared `server_scope` service and its own `RequestUserKey` value
- **AND** after both calls complete, both callbacks SHALL have run and `server_scope` SHALL retain zero disposed child scopes

### Requirement: DIScope shall form a hierarchy and activate as a context manager [REQ-DI-009]

- **Boundary**: `api`

`DIScope` SHALL form a parent-child tree whose root has no parent; resolution SHALL delegate to the parent for absent keys. Entering a scope as a context manager SHALL make it active, and exiting SHALL restore the previously active scope, including after a descendant scope became active inside the block.

#### Scenario: [API] Child scope delegates to its parent

- **WHEN** a developer creates a parent `DIScope` and a child `DIScope` with that parent, and a descendant component of the child calls `inject` for a parent-provided key
- **THEN** the parent-provided value SHALL be returned

#### Scenario: [API] Context manager activates a scope for standalone use

- **WHEN** a developer writes `with DIScope({ServiceKey: service}):` and calls `inject(ServiceKey)` inside the block
- **THEN** `service` SHALL be returned
- **AND** after the block, `inject(ServiceKey, default=None)` SHALL return `None` when no outer scope provides it

#### Scenario: [API] Nested scopes restore the outer scope on exit

- **WHEN** an outer scope is entered, an inner scope is entered, and component setup inside the inner block calls `provide()`
- **THEN** `inject()` inside the inner scope SHALL resolve the inner provider first, then the outer provider
- **AND** exiting each block SHALL restore the scope active before that block was entered

### Requirement: DIScope shall register providers and lazily create component child scopes [REQ-DI-010]

- **Boundary**: `api`

`DIScope(providers, parent)` SHALL register initial providers immediately. The first component `provide()` SHALL create one child scope for that component's providers; no `provide()` SHALL create none. Re-providing a key SHALL replace its value in that scope.

#### Scenario: [API] Initial providers are registered on construction

- **WHEN** a developer creates `DIScope({RouterKey: router, ApiKey: "url"})` and enters it
- **THEN** `inject(RouterKey)` SHALL return `router`
- **AND** `inject(ApiKey)` SHALL return `"url"`

#### Scenario: [API] First provide creates one component child scope

- **WHEN** a component setup calls `provide(ThemeKey, theme)` and then `provide(AuthKey, auth)`
- **THEN** both keys SHALL resolve for that component and its descendants
- **AND** neither key SHALL be provided by the parent scope

#### Scenario: [API] Component with no provide uses the parent scope

- **WHEN** a component setup does not call `provide()` and calls `inject(ThemeKey)` for a parent-provided key
- **THEN** the parent-provided value SHALL be returned

#### Scenario: [API] Callable provider is invoked once and cached

- **WHEN** a developer provides a zero-argument factory callable under a key and injects that key twice
- **THEN** the factory SHALL be invoked exactly once
- **AND** both injections SHALL return the same object

### Requirement: DIScope dispose shall detach children and invalidate the scope tree [REQ-DI-011]

- **Boundary**: `api`

`dispose()` SHALL be idempotent, recursively dispose child scopes, detach the disposed scope from its parent, and clear its providers without closing provided values. Resolution through a disposed scope SHALL fall through to its parent or the supplied default; `provide()` and child creation on a disposed scope SHALL raise `RuntimeError`.

#### Scenario: [API] Disposing a scope detaches and invalidates its subtree

- **WHEN** a component scope with a descendant scope is disposed
- **THEN** resolution from a descendant SHALL skip the disposed scope and fall through to its parent or the supplied default
- **AND** `provide()` and child creation on the disposed scope SHALL raise `RuntimeError`

#### Scenario: [API] Disposing does not close provided values

- **WHEN** a scope provides a connection object and the scope is then disposed
- **THEN** the connection object SHALL NOT be closed by disposal
- **AND** cleanup SHALL remain the caller's responsibility through a destroy hook or a per-call `AsyncExitStack`

#### Scenario: [API] Repeated child disposal retains no disposed children

- **WHEN** a long-lived parent scope repeatedly creates a child scope and disposes it
- **THEN** the parent SHALL retain zero disposed child scopes after all children are disposed

### Requirement: DI scope isolation shall separate apps, render contexts, and requests [REQ-DI-012]

- **Boundary**: `contract`

Each render context SHALL own a root `DIScope` reached through `app.di_scope` only while that context is active. Disposing a context SHALL end resolution through its disposed tree without evicting another live context's scope. Fetch and RPC middleware registries SHALL be fresh per context, resolved through the active scope, and disposed with it.

#### Scenario: [Contract] App DI scope is available only inside an active render context

- **WHEN** a developer reads `app.di_scope` with no active render context
- **THEN** `AttributeError` SHALL be raised
- **WHEN** a developer reads `app.di_scope` inside an active render context and enters it
- **THEN** `inject()` SHALL resolve values provided at the render-context root

#### Scenario: [Contract] Disposing a context unwinds only its own scope tree

- **WHEN** component setup made a child scope active, that scope's render context is disposed, and a different live context's scope is active
- **THEN** `inject()` SHALL NOT resolve values from the disposed tree
- **AND** the different live context's scope SHALL remain active and resolvable

#### Scenario: [Contract] Disposing the newest context restores the oldest live context

- **WHEN** three render contexts are active in creation order, the middle context is disposed first, and the newest context is then disposed
- **THEN** `inject()` SHALL resolve values from the oldest still-live context
- **AND** disposing that oldest context SHALL end resolution through its tree

#### Scenario: [Contract] Middleware registrations are isolated per request context

- **WHEN** two SSR requests render concurrently and a middleware is registered in one request's context
- **THEN** the other request's middleware chain SHALL NOT resolve that registration

## REMOVED Requirements

### Requirement: inject shall resolve values from the active DI scope
**Reason**: Refreshed with a REQ-DI identifier, a single `api` Boundary, and shortened scenarios; retired `di-scope` contracts are absorbed as observable scope behavior in REQ-DI-009 through REQ-DI-012, with permanent fallback mechanics governed by `render-context-invariants`.
**Migration**: Replaced by REQ-DI-001 in the ADDED Requirements of this delta.

### Requirement: inject shall raise InjectionError for unprovided keys
**Reason**: Refreshed with a REQ-DI identifier and an explicit no-scope case.
**Migration**: Replaced by REQ-DI-002 in the ADDED Requirements of this delta.

### Requirement: inject shall support optional default values
**Reason**: Refreshed to the verified runtime return behavior; the unverified static return-type union claim is removed.
**Migration**: Replaced by REQ-DI-003 in the ADDED Requirements of this delta.

### Requirement: InjectionKey shall provide type-safe token keys
**Reason**: Refreshed to verified identity, equality, hashing, and `repr` behavior; the unverified type-checker inference claim is removed.
**Migration**: Replaced by REQ-DI-004 in the ADDED Requirements of this delta.

### Requirement: Class-type keys shall resolve service instances
**Reason**: Refreshed to verified behavior for class values and built-in type keys; the former undefined-behavior case is replaced with the verified resolution rule.
**Migration**: Replaced by REQ-DI-005 in the ADDED Requirements of this delta.

### Requirement: DI values shall be non-reactive by default
**Reason**: Refreshed with a REQ-DI identifier and shortened by-reference transfer scenarios.
**Migration**: Replaced by REQ-DI-006 in the ADDED Requirements of this delta.

### Requirement: Worker RPC execution shall provide hierarchical worker and per-call DI scopes
**Reason**: Refreshed under 400 characters as a single `contract` Boundary with the same two isolation intents.
**Migration**: Replaced by REQ-DI-007 in the ADDED Requirements of this delta.

### Requirement: Server RPC execution SHALL provide hierarchical server, connection, and per-call DI scopes
**Reason**: Refreshed under 400 characters as a single `contract` Boundary with the concurrent-isolation intent retained.
**Migration**: Replaced by REQ-DI-008 in the ADDED Requirements of this delta.
