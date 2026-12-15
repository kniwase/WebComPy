## ADDED Requirements

### Requirement: webcompy_testing SHALL provide test_rpc_context for browserless server RPC handler and middleware testing

`webcompy_testing` SHALL export `test_rpc_context` as a sync and async context manager entering an isolated child `DIScope` (`parent_scope` optional) providing normalized `RpcRequestContext` (`transport="in_process"` default), `RpcResponseMeta`, `contextlib.AsyncExitStack`, and optional `providers`, yielding a handle with `.request`, `.response`, `.scope`, and `.exit_stack`, and awaiting `exit_stack.aclose()` before `scope.dispose()` on `async with` exit.

#### Scenario: Unit-testing an authenticated RPC procedure and response cookie mutation in-process

- **WHEN** a unit test runs `async with test_rpc_context(headers={"Authorization": "Bearer t1"}, cookies={"sid": "old"}, providers={DbKey: fake_db}) as ctx:` and directly awaits a bound RPC implementation function that injects `RpcRequestContext`, `RpcResponseMeta`, `DbKey`, and `contextlib.AsyncExitStack`
- **THEN** the procedure SHALL read `ctx.request.header("authorization") == "Bearer t1"` and `fake_db`, record cookies/headers inspectable on `ctx.response`, and run its `AsyncExitStack` cleanup callbacks upon exiting the `async with` block
- **WHEN** synchronous `with test_rpc_context() as ctx:` is exited after registering an async callback on `ctx.exit_stack`
- **THEN** `RuntimeError` SHALL be raised instructing the caller to use `async with`
