## MODIFIED Requirements

### Requirement: ServerFetchPort shall expose transfer data

`ServerFetchPort.get_transfer_data() -> dict[str, TransferFetchEntry]` SHALL return cached self-site textual responses while excluding external URLs, `204` or empty responses, and any response with `application/vnd.webcompy.rpc-frame+bin`, `application/vnd.webcompy.rpc-stream+bin`, or another non-textual binary `Content-Type` regardless of size, protecting SSR HTML and hybrid `boot_app` payloads from binary bloat.

#### Scenario: get_transfer_data returns only self-site responses

- **WHEN** the cache contains both self-site textual JSON responses and external responses and `get_transfer_data()` is called
- **THEN** the returned dict SHALL contain only the self-site textual entries matching `TransferFetchEntry`

#### Scenario: WCPB and binary Content-Type responses are excluded from SSR hydration baking

- **WHEN** an SSR render performs both a non-binary JSON RPC call (`Content-Type: application/json`) and a binary WCPB RPC call (`Content-Type: application/vnd.webcompy.rpc-frame+bin`)
- **THEN** `ServerFetchPort.get_transfer_data()` SHALL include the `application/json` entry and SHALL omit the `application/vnd.webcompy.rpc-frame+bin` entry so the live client fetches the binary payload directly without MicroPython main-thread relay
