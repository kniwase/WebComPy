# Delta for rpc-streaming

## MODIFIED Requirements

### Requirement: SSR shall return an empty finished stream with a warning and no transfer [REQ-RPCSTR-005]

- **Boundary**: `api`

Outside a live browser client (SSR/SSG), stream client APIs SHALL NOT dispatch in-process or over the network, SHALL NOT use the fetch transfer cache, and SHALL NOT add stream items or state to the hydration transfer payload. They SHALL emit a `UserWarning` and return an empty stream with `state == CLOSED`.

#### Scenario: [API] SSG produces an empty stream

- **WHEN** a page using a `StreamingProcedure` contract call (`export_chunks(http_client, ...)`) is statically generated
- **THEN** no HTTP request SHALL be issued
- **AND** the returned stream SHALL be immediately empty with `state == CLOSED`
- **AND** the hydration payload SHALL contain no entry for the stream
