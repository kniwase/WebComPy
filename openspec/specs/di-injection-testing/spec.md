# di-injection-testing Specification

## Purpose

Verification specification for `di-injection`: each requirement traces exactly one `REQ-DI-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed scopes, fake providers, and fake RPC procedures, without a browser or network access.

## Requirements

### Requirement: active scope resolution verification [TEST-DI-001]

- **Traces**: `REQ-DI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; app-level provider resolution, parent component provider resolution, child shadowing parent for same key
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an app-level provider resolves in a nested component, a parent provider resolves in its child, and a child provider shadows the parent provider for the same key.

#### Scenario: Traced requirement 001 holds

- **WHEN** providers are registered at app, parent, and child scopes and `inject()` is called from a grandchild
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: unprovided key verification [TEST-DI-002]

- **Traces**: `REQ-DI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unprovided key inside active scope InjectionError, no active/app scope InjectionError, key name in error message
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `inject()` for an unprovided key raises `InjectionError` whose message includes the key name or representation, both with an active scope and with no active or app-level scope.

#### Scenario: Traced requirement 002 holds

- **WHEN** `inject()` is called for an unprovided key inside a scope and with no scope at all
- **THEN** every stated pass criterion SHALL hold with exact exception type and message content

### Requirement: optional default verification [TEST-DI-003]

- **Traces**: `REQ-DI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default=None unprovided return, typed default return, registered provider overriding default
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `default=None` returns `None` with no exception when unprovided, a typed default returns that default object, and a supplied provider wins over any default.

#### Scenario: Traced requirement 003 holds

- **WHEN** `inject()` runs with `None`, a typed default, and a registered provider for the same key
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: InjectKey identity verification [TEST-DI-004]

- **Traces**: `REQ-DI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; InjectKey[T] typed resolution, same-name distinct identity/hash/inequality, cross-key failure, repr name inclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a value provided under `InjectKey[str]` resolves by that key, two keys with one name are unequal and hash distinctly, cross-key resolution fails, and `repr` includes the name.

#### Scenario: Traced requirement 004 holds

- **WHEN** two same-name keys are constructed and only the second key is provided
- **THEN** every stated pass criterion SHALL hold with exact identity, equality, hash, and `repr` outcomes

### Requirement: class-type key verification [TEST-DI-005]

- **Traces**: `REQ-DI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; service class instance identity, uninvoked class value return, built-in str key resolution, unprovided str InjectionError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a service instance provided under its class key resolves by identity, a provided class value returns uninvoked, a built-in type key resolves its provided value, and an unprovided built-in type key raises `InjectionError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** class keys and the built-in type `str` are provided and injected, and `str` is then injected unprovided without a default
- **THEN** every stated pass criterion SHALL hold with exact object identity and exception type

### Requirement: non-reactive transfer verification [TEST-DI-006]

- **Traces**: `REQ-DI-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; signal reference identity, plain value local reassignment isolation, provider variable reassignment isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an injected signal object is the identical provided object, an injected plain value equals the provided value after local reassignment of the first reference, and reassigning the provider variable leaves earlier injections holding the original object.

#### Scenario: Traced requirement 006 holds

- **WHEN** a signal object and a plain value are provided, injected, and the provider variable is reassigned
- **THEN** every stated pass criterion SHALL hold with exact object identity and value equality

### Requirement: worker per-call scope verification [TEST-DI-007]

- **Traces**: `REQ-DI-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; worker-lifetime/parent provider resolution, per-call AsyncExitStack cleanup on return/error/cancellation, concurrent per-call isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a handler resolves worker-lifetime and parent providers plus an active `contextlib.AsyncExitStack`, stack callbacks run before per-call disposal on return, error, and cancellation, and two concurrent calls resolve distinct per-call values that do not persist on `server.di_scope`.

#### Scenario: Traced requirement 007 holds

- **WHEN** fake worker procedures run concurrently, return, raise, and are cancelled against one worker server
- **THEN** every stated pass criterion SHALL hold with exact values, callback counts, and ordering

### Requirement: server per-call scope verification [TEST-DI-008]

- **Traces**: `REQ-DI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; shared server_scope service with concurrent per-call isolation, AsyncExitStack callback execution across return/error/cancellation, zero retained disposed children
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two concurrent server calls resolve the shared `server_scope` service and distinct per-call values, both registered `AsyncExitStack` callbacks run, and `server_scope` retains zero disposed child scopes after completion, error, or cancellation.

#### Scenario: Traced requirement 008 holds

- **WHEN** fake server procedures run concurrently against one `server_scope` through return, error, and cancellation paths
- **THEN** every stated pass criterion SHALL hold with exact values, callback counts, and a retained-child count of zero

### Requirement: scope hierarchy and context manager verification [TEST-DI-009]

- **Traces**: `REQ-DI-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; child-to-parent delegation, DIScope context manager activation/exit default, nested scope restoration on exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a child scope resolves a parent-only key, `inject()` inside a `with DIScope({...})` block returns the registered value and returns the default after exit, and exiting nested scopes restores each outer scope in order.

#### Scenario: Traced requirement 009 holds

- **WHEN** parent and child scopes are constructed and nested `with` blocks are entered and exited, including a `provide()` call inside the inner block
- **THEN** every stated pass criterion SHALL hold with exact value equality at each entry and exit point

### Requirement: provider registration verification [TEST-DI-010]

- **Traces**: `REQ-DI-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial constructor providers, lazy single child scope on provide(), zero-provide parent fallback, re-provide replacement, single-call cached factory
- **Pass-Criteria**: The traced behavior SHALL hold exactly: construction registers initial providers, a component's two `provide()` calls resolve for its descendants and not from the parent scope, a component with no `provide()` resolves the parent value, re-providing replaces the earlier value, and a callable provider is invoked exactly once across two injections.

#### Scenario: Traced requirement 010 holds

- **WHEN** scopes are constructed with initial providers and component setups run with zero, one, repeated, and callable providers
- **THEN** every stated pass criterion SHALL hold with exact values, provider visibility, and factory call count of one

### Requirement: dispose lifecycle verification [TEST-DI-011]

- **Traces**: `REQ-DI-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; idempotent double dispose, disposed-scope skip to parent/default, disposed provide/child RuntimeError, unclosed provided connection, zero retained children
- **Pass-Criteria**: The traced behavior SHALL hold exactly: disposing a scope twice succeeds, descendant resolution skips the disposed scope to its parent or default, `provide()` and child creation on the disposed scope raise `RuntimeError`, a provided connection object stays unclosed, and a parent retains zero disposed children after repeated create-and-dispose cycles.

#### Scenario: Traced requirement 011 holds

- **WHEN** a scope tree is disposed twice, resolution and registration are attempted on the disposed scope, and a parent cycles child scopes repeatedly
- **THEN** every stated pass criterion SHALL hold with exact exception types, resolution values, close-call count of zero, and retained-child count of zero

### Requirement: scope isolation verification [TEST-DI-012]

- **Traces**: `REQ-DI-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; app.di_scope active-context AttributeError boundary, partial/out-of-order context disposal isolation, per-context middleware registry isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `app.di_scope` raises `AttributeError` with no active render context and resolves root providers inside one, disposing one context ends resolution through its tree while a foreign live scope stays resolvable, and a middleware registered in one concurrent SSR context is absent from the other context's chain.

#### Scenario: Traced requirement 012 holds

- **WHEN** `app.di_scope` is read inside and outside a context, one of two live contexts is disposed, and middleware is registered during one of two concurrent SSR renders
- **THEN** every stated pass criterion SHALL hold with exact exception type, resolved values, and chain contents
