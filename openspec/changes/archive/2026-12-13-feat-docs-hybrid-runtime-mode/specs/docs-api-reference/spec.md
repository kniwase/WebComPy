# Spec Delta

## MODIFIED Requirements

### Requirement: The API Reference category shall cover all four packages

`docs_app` SHALL register an `API Reference` category at `/documents/api/` whose pages cover: core runtime packages (`app`/`config`, `components`, `elements` including `BoundingClientRect` and `DomNodeRef.get_bounding_client_rect`, `signal`, `template`, `router`+`di`, data-layer and `worker` modules including `inject_worker_peer` and `PeerChannelRequest`, and `utils` including `is_live_client`), `webcompy.ui` (theme, code block, components, styles), server/CLI packages (`webcompy_server` including `PrebuildManifest` hybrid fields, `webcompy_cli` including `WebComPyBuildConfig.runtime_mode`, `rpc`, `hydration`, and `ports` including `StoragePort`, `STORAGE_PORT_KEY`, and `ServerStoragePort`), and `webcompy_testing` (including `FakeStoragePort` and `InProcessWorkerPort`). Each page SHALL list symbols alphabetically within topic clusters and cross-link to the Basic/Advanced pages (including `/documents/advanced/hybrid-runtime`) that teach the concepts.

#### Scenario: Complete public API surface coverage check passes with zero drift
- **WHEN** `uv run python scripts/generate_api_reference.py --check` and `tests/test_docs_api_reference.py` run
- **THEN** every symbol in the resolved public API surface across `webcompy`, `webcompy_server`, `webcompy_cli`, and `webcompy_testing` SHALL appear on exactly one API Reference page with zero unmapped, ambiguous, or drifted symbols
