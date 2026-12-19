## MODIFIED Requirements

### Requirement: The API Reference category shall cover all four packages

`docs_app` SHALL register an `API Reference` category at `/documents/api/` whose pages cover all six workspace packages: core runtime packages (`app`/`config`, `components`, `elements` including `BoundingClientRect` and `DomNodeRef.get_bounding_client_rect`, `signal`, `template`, `router`+`di` including `/documents/api/elements-and-routing` documenting `SubRouter` and the decorator/imperative registration and verb hook methods on `Router` (`page`, `add_page`, `add_lazy_page`, `include_router`, `not_found`, `add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`), data-layer and `worker` modules including `inject_worker_peer` and `PeerChannelRequest`, and `utils` including `is_live_client`), `webcompy.ui` (theme, code block, components, styles), server/CLI packages (`webcompy_server` including `PrebuildManifest` hybrid fields, `webcompy_cli` including `WebComPyBuildConfig.runtime_mode`, `rpc`, `hydration`, and `ports` including `StoragePort`, `STORAGE_PORT_KEY`, and `ServerStoragePort`), `webcompy_testing` (including `FakeStoragePort` and `InProcessWorkerPort`), and data packages (`/documents/api/data-packages` for `webcompy_data` and `webcompy_data_server`). Each page SHALL list symbols alphabetically within topic clusters and cross-link to the Basic/Advanced pages (including `/documents/basic/routing`, `/documents/advanced/routing-deep-dive`, `/documents/advanced/hybrid-runtime`, and data-layer guides) that teach the concepts.

#### Scenario: Complete public API surface coverage check passes with zero drift

- **WHEN** `uv run python scripts/generate_api_reference.py --check` and `tests/test_docs_api_reference.py` run
- **THEN** every symbol in the resolved public API surface across `webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`, `webcompy_data`, and `webcompy_data_server` SHALL appear on exactly one API Reference page with zero unmapped, ambiguous, or drifted symbols

#### Scenario: Complete public API surface coverage check passes with `SubRouter` exported

- **WHEN** `uv run python scripts/generate_api_reference.py --check` and `uv run pytest tests/test_docs_api_reference.py` run after exporting `SubRouter` from `webcompy.router`
- **THEN** `SubRouter` and all public `Router` methods SHALL appear in `docs_app/documents/api_core_elements_routing.md` with zero unmapped, ambiguous, or drifted symbols
