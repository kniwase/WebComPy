## MODIFIED Requirements

### Requirement: Middleware may mutate args and headers before next

Client `RpcMiddleware` MAY replace `ctx.params` (before WCPB extraction) or mutate `ctx.headers` before calling `next(ctx)`. Merged headers SHALL combine onto the transport headers while preserving the transport-selected `Content-Type` (`application/json` when post-middleware params extract zero binary buffers, or `application/vnd.webcompy.rpc-frame+bin` when binary buffers exist) regardless of middleware header mutations.

#### Scenario: Header injection reaches the wire

- **WHEN** middleware sets `ctx.headers["Authorization"] = "Bearer t"` on a non-binary or binary RPC call
- **THEN** the underlying `FetchPort` receives `Authorization: Bearer t` alongside the transport-selected `Content-Type` (`application/json` or `application/vnd.webcompy.rpc-frame+bin`)

#### Scenario: Params substitution

- **WHEN** middleware replaces `ctx.params` with a new dataclass instance (with or without `bytes` fields) matching the procedure contract
- **THEN** WCPB extraction and envelope encoding SHALL reflect the substituted `ctx.params` instance
