# Spec Delta

## ADDED Requirements

### Requirement: InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution for split worker modules

`InProcessWorkerPort(*, noop=False, resolve_entrypoints=False)` SHALL default `resolve_entrypoints` to `False` so unit tests do not implicitly import heavyweight worker implementation modules. `InProcessWorkerPort.register_entrypoint(target, *, name=None) -> WebWorker` SHALL accept either a `"<module>:<attr>"` dotted entrypoint string or a `WorkerDescriptor` exposing a non-empty `entrypoint`, dynamically import and traverse the module attribute without requiring CLI packages, validate that the resolved object is a `WebWorker`, register it under `name` (defaulting to `target.name` for descriptors or the resolved `WebWorker.name`), and return it. When `resolve_entrypoints=True` and `noop=False`, `InProcessWorkerPort.spawn(worker)` SHALL lazily resolve any non-empty `worker.entrypoint` (`!= ""`) via `register_entrypoint()` when no explicit worker is already registered for `worker.name` and `worker` either is not a `WebWorker` or carries no bound RPC procedures or subscriptions, caching the resolved worker under `worker.name` and preserving `worker.name` on the resulting connection so `fail_worker(worker.name)` matches aliased workers; unregistered unbound `WebWorker` instances with `entrypoint == ""` SHALL still fall back to `worker` directly so unknown-method RPC behavior remains testable, while unregistered non-`WebWorker` descriptors with `entrypoint == ""` and any descriptor or string with whitespace-only or non-`str` entrypoints SHALL raise `WebComPyException`. Any worker explicitly registered via `register()` SHALL always take precedence.

#### Scenario: Default resolve_entrypoints False avoids importing heavy implementation modules

- **WHEN** an app declares a contract-only `WebWorker("math", entrypoint="missing_or_heavy.impl:worker")` with no bound handlers
- **AND** a test instantiates `InProcessWorkerPort()` (default `resolve_entrypoints=False`) and calls `port.register(mock_worker)`
- **THEN** `port.spawn(contract_worker)` SHALL route calls to `mock_worker` without importing `"missing_or_heavy.impl"`

#### Scenario: register_entrypoint explicitly loads and registers a split worker implementation

- **WHEN** a test calls `resolved = port.register_entrypoint("my_pkg.workers.math_impl:worker")` or `port.register_entrypoint(contract_worker)`
- **THEN** `InProcessWorkerPort` SHALL import the implementation module, verify the resolved object is a `WebWorker`, register it under the target worker name, return the resolved `WebWorker`, and execute calls against it on `spawn()`

#### Scenario: resolve_entrypoints True lazily resolves unbound descriptors and respects register overrides and noop mode

- **WHEN** `port = InProcessWorkerPort(resolve_entrypoints=True)` spawns an unregistered contract `WebWorker` whose `.rpc` has no bound procedures and whose `.entrypoint` points to a valid implementation `WebWorker`
- **THEN** `port.spawn(contract_worker)` SHALL import and cache the entrypoint `WebWorker` on first spawn and execute its bound handlers
- **AND** when `port.register(override_worker)` was called beforehand, `spawn()` SHALL use `override_worker` without importing `entrypoint`
- **AND** when `port = InProcessWorkerPort(noop=True, resolve_entrypoints=True)`, `spawn()` SHALL return an SSR no-op connection without importing `entrypoint`

#### Scenario: Invalid entrypoint or non-WebWorker target raises WebComPyException

- **WHEN** `register_entrypoint()` encounters an empty/whitespace or non-`str` entrypoint, malformed `<module>:<attr>` syntax, unimportable module, missing attribute, or non-`WebWorker` target, OR `spawn()` (with `resolve_entrypoints=True` on an unregistered unbound worker) encounters a non-`WebWorker` descriptor (even with `entrypoint == ""`) or a non-empty (`!= ""`) whitespace-only, non-`str`, malformed, unimportable, missing, or non-`WebWorker` entrypoint
- **THEN** `InProcessWorkerPort` SHALL raise `WebComPyException`
