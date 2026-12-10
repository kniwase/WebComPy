# Spec Delta: docs-site-documents

## ADDED Requirements

### Requirement: Guides shall document worker dependency isolation, module splitting, and external packages

`docs_app/documents/web_workers.md` SHALL document split contract/implementation modules, layered `WebWorker` config merging (`config`, `inherit_config`), `WorkerBuildConfig`, external `package_path` (`uv` workspaces), static AST checks, `start --dev` reload, split `InProcessWorkerPort` testing, and PWA deferral while keeping its seven H2 headings. Server & Tooling and PWA guides SHALL sync without breaking CLI flag parity.

#### Scenario: Web Workers guide covers isolation patterns while preserving H2 TOC structure
- **WHEN** `docs_app/documents/web_workers.md` is rendered at `/documents/advanced/web-workers`
- **THEN** all seven H2 headings (`When to use`, `Setup`, `Recipes`, `Behavior notes`, `Testing`, `Pitfalls`, `Next steps`) SHALL remain present
- **AND** the guide SHALL explain contract/implementation splitting, `inherit_config=True|False`, `WorkerBuildConfig` (`dependencies`, `dependencies_from`, `package_path`), and split-module `InProcessWorkerPort` testing

#### Scenario: Server, Tooling, and PWA guides reflect worker isolation and CLI flag parity
- **WHEN** `server_project_configuration.md`, `server_serving_modes.md`, `server_cli_reference.md`, `server_testing.md`, and `pwa.md` are inspected and `tests/test_docs_cli_reference.py` runs
- **THEN** `WorkerBuildConfig`, `worker_{slug}_deps-*.zip`, `<meta name="webcompy-worker-configs">`, `PrebuildManifest.worker_packages` / `worker_dep_archives`, external `pyproject.toml` `--sync`, split-module `InProcessWorkerPort` helpers, and PWA precache deferral SHALL be documented
- **AND** `tests/test_docs_cli_reference.py` SHALL continue to pass with exact CLI parser flag parity

### Requirement: Examples section shall include a Matplotlib in Worker showcase page

`docs_app/docs_manifest.py` SHALL register `/documents/examples/worker-matplotlib` (`example_worker_matplotlib.md` via `example_worker_matplotlib.py`) in `Examples` immediately after `/documents/examples/web-workers` (82 pages, 21 demos). The page SHALL embed `worker.py` source, cover in-app split and external `package_path` CLI wiring, and cross-link `web_workers.md`, `example_matplotlib.md`, and `example_web_workers.md`.

#### Scenario: Manifest order, Prev/Next paging, and LLM counts reflect worker-matplotlib
- **WHEN** `tests/test_docs_manifest.py`, `tests/test_docs_links.py`, `tests/test_docs_llms.py`, and `scripts/check_llms_docs.py` run
- **THEN** `/documents/examples/worker-matplotlib` SHALL follow `/documents/examples/web-workers` in `Examples` and precede `/documents/migration/from-jinja2-fastapi`
- **AND** `collect_llms_pages()` SHALL report 82 manifest pages and 21 demo-backed pages with valid reciprocal links and zero broken `.md` targets
