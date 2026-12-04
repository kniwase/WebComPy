# Changelog

All notable changes to WebComPy are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
and [PEP 440](https://peps.python.org/pep-0440/) (including pre-releases such as
`0.0.14rc1`); while the major version is `0`, breaking changes increment the minor version.

Each released version gets one dated section (`## [X.Y.Z] - YYYY-MM-DD`, newest
first) added by its release pull request (`chore/release-<version>`). Combined
with tag absence on `origin`, the section acts as the Release Intent Gate for
automated PyPI publication and `v<version>` tagging; GitHub Release pages are
authored manually from those tags. Merging commits without a new untagged
version section performs no release.

## [Unreleased]

## [0.0.15] - 2026-12-04

### Fixed

- Fixed borrowed-proxy errors in standalone PyScript apps by proxying browser timer and animation-frame callbacks.
- Fixed `webcompy init` creating `static/` at the project root instead of `app/static/`.
- Updated the standalone PyScript HTML example in `README.md` and `README.ja.md`.

## [0.0.14] - 2026-12-04

Major release introducing a four-package architecture, modernized Signal reactivity and component APIs, full SSR/SSG hydration, and first-party UI, RPC, and testing tooling. See https://webcompy.net/documents/ for full documentation.

### Breaking Changes

- **Runtime requirements**: Raised minimum Python version to 3.12+ (supporting through 3.14) and migrated from PyScript `alpha` to PyScript `2026.7.3` (Pyodide `314.0.3`).
- **Four-package split**: Split server, CLI, and testing tools out of `webcompy` into lockstep packages `webcompy-server`, `webcompy-cli`, and `webcompy-testing` (also available as `webcompy[server]`, `webcompy[cli]`, and `webcompy[testing]`).
- **Signals & components**: Replaced `webcompy.reactive` (`Reactive`) and `AsyncComputed` with `webcompy.signal` (`Signal`, `Computed`, `effect`, `snake_case` setup composables) and `AsyncResult`; removed class-style components in favor of `@define_component()` custom elements.
- **Configuration**: Replaced `WebComPyConfig` with separated `WebComPyAppConfig` (browser) and `WebComPyBuildConfig` / `WebComPyServerConfig` (build and server).

### Highlights

- **Fine-grained reactivity & hydration**: Push/pull `Signal` graph with direct DOM updates, SSR-to-browser state transfer (`use_state`, `use_async_result`), and full DOM hydration.
- **Core architecture**: Scoped dependency injection (`provide`/`inject`), plugin system (`WebComPyPlugin`), keyed list reconciliation (`repeat`), `ErrorBoundary`, `Suspense`, `ClientOnly`, `Teleport`, and `Transition`.
- **Templates, routing & data**: HTML and CommonMark/GFM Markdown templates, nested/lazy routing with guards, reactive forms (`use_form`, `:bind`), browser storage, typed `HttpClient` with middleware, SSE/WebSocket composables, typed JSON-RPC 2.0, and i18n.
- **UI toolkit & styling**: First-party headless and themed UI components with CSS design tokens, nested scoped CSS, and zero-FOIT theme persistence.
- **Server, CLI & testing**: `prebuild`, `lock`, and `inspect` CLI commands, FastAPI/Starlette ASGI integration, standalone offline builds, PWA support, `llms.txt` documentation endpoints, and `webcompy-testing` (`TestRenderer`, ASGI client, PyScript browser test runner).
