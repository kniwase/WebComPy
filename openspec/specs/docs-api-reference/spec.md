# Docs API Reference

## Purpose

Maintains the generated-plus-authored API Reference documentation layer under `/documents/api/`: a single-source-of-truth AST skeleton generator shared with the docstring coverage checker (`scripts/_api_surface.py` and `scripts/generate_api_reference.py`), CI drift detection (`--check`), complete public API surface coverage across all four packages, and strict separation between lookup reference pages and conceptual Basic/Advanced guides.

## Requirements

### Requirement: Generated skeletons shall back the API Reference pages

A script `scripts/generate_api_reference.py` SHALL resolve the public API surface (reusing the shared resolver with the docstring checker) and emit/update Markdown skeleton sections for the API Reference pages: per public symbol a heading, signature line, and docstring-derived parameter/returns/raises listing, leaving author regions untouched. Running the script with `--check` SHALL exit non-zero when any committed page's generated region differs from current code.

#### Scenario: Public API changes without reference refresh

- **WHEN** a public symbol signature changes in `packages/*/src` and the reference pages are regenerated with `--check`
- **THEN** the check fails listing the drifted pages and symbols

#### Scenario: Author prose survives regeneration

- **WHEN** the generator runs against a page containing `<!-- author:start -->` regions
- **THEN** only generated regions are rewritten and author regions are preserved verbatim

### Requirement: The API Reference category shall cover all four packages

`docs_app` SHALL register an `API Reference` category at `/documents/api/` whose pages cover all six workspace packages: core runtime packages (`app`/`config`, `components`, `elements` including `BoundingClientRect` and `DomNodeRef.get_bounding_client_rect`, `signal`, `template`, `router`+`di` including `/documents/api/elements-and-routing` documenting `SubRouter` and the decorator/imperative registration and verb hook methods on `Router` (`page`, `add_page`, `add_lazy_page`, `include_router`, `not_found`, `add_before_change_hook`, `add_after_change_hook`, `add_route_error_hook`), data-layer and `worker` modules including `inject_worker_peer` and `PeerChannelRequest`, and `utils` including `is_live_client`), `webcompy.ui` (theme, code block, components, styles), server/CLI packages (`webcompy_server` including `PrebuildManifest` hybrid fields, `webcompy_cli` including `WebComPyBuildConfig.runtime_mode`, `rpc`, `hydration`, and `ports` including `StoragePort`, `STORAGE_PORT_KEY`, and `ServerStoragePort`), `webcompy_testing` (including `FakeStoragePort` and `InProcessWorkerPort`), and data packages (`/documents/api/data-packages` for `webcompy_data` and `webcompy_data_server`). Each page SHALL list symbols alphabetically within topic clusters and cross-link to the Basic/Advanced pages (including `/documents/basic/routing`, `/documents/advanced/routing-deep-dive`, `/documents/advanced/hybrid-runtime`, and data-layer guides) that teach the concepts.

#### Scenario: Complete public API surface coverage check passes with zero drift

- **WHEN** `uv run python scripts/generate_api_reference.py --check` and `tests/test_docs_api_reference.py` run
- **THEN** every symbol in the resolved public API surface across `webcompy`, `webcompy_server`, `webcompy_cli`, `webcompy_testing`, `webcompy_data`, and `webcompy_data_server` SHALL appear on exactly one API Reference page with zero unmapped, ambiguous, or drifted symbols

#### Scenario: Complete public API surface coverage check passes with `SubRouter` exported

- **WHEN** `uv run python scripts/generate_api_reference.py --check` and `uv run pytest tests/test_docs_api_reference.py` run after exporting `SubRouter` from `webcompy.router`
- **THEN** `SubRouter` and all public `Router` methods SHALL appear in `docs_app/documents/api_core_elements_routing.md` with zero unmapped, ambiguous, or drifted symbols

### Requirement: The reference layer shall not duplicate conceptual prose

API Reference pages SHALL confine hand-written content to lookup aids (links, see-also, deprecation notes); explanatory prose SHALL live in Basic/Advanced pages and be referenced by link.

#### Scenario: Conceptual prose lives elsewhere

- **WHEN** an API Reference page needs to explain reactivity semantics
- **THEN** it links to the Basic reactive-state page instead of restating the explanation
