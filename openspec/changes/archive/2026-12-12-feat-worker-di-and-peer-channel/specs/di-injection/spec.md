# Spec Delta

## ADDED Requirements

### Requirement: Worker RPC execution shall provide hierarchical worker and per-call DI scopes
`WorkerServer` SHALL own a worker-lifetime `DIScope` (`server.di_scope`, delegating to an optional `parent_scope` when supplied) and SHALL execute every inbound RPC dispatch (unary or batch) and every streaming generator call inside an isolated per-call child `DIScope` created from `server.di_scope`. Each per-call child `DIScope` SHALL provide a `contextlib.AsyncExitStack` instance resolvable via `inject(contextlib.AsyncExitStack)`. When the call or stream completes, raises, or is cancelled, `WorkerServer` SHALL await `stack.aclose()` while the per-call `DIScope` is still active and SHALL subsequently call `call_scope.dispose()`.

#### Scenario: Resolving worker-lifetime providers and per-call AsyncExitStack inside a worker handler
- **WHEN** a provider is registered on `server.di_scope` (or an inherited test `parent_scope`) and a bound worker `Procedure` or `StreamingProcedure` calls `inject(ProviderKey)` and `stack = inject(contextlib.AsyncExitStack)`
- **THEN** `inject(ProviderKey)` SHALL return the worker-lifetime or parent-provided value
- **AND** `stack` SHALL be an active `AsyncExitStack` whose registered async callbacks execute before `call_scope` is disposed when the procedure returns, raises, or is cancelled

#### Scenario: Concurrent worker RPC calls isolate per-call DI mutations
- **WHEN** two concurrent async `Procedure` or `StreamingProcedure` calls execute simultaneously on the same `WorkerServer` and each calls `provide(CallLocalKey, distinct_value)`
- **THEN** `inject(CallLocalKey)` in each task SHALL resolve its own `distinct_value` without leaking to the concurrent call or persisting on `server.di_scope` after completion
