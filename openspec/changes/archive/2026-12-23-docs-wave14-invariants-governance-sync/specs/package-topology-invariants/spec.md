# Delta for package-topology-invariants

## MODIFIED Requirements

### Requirement: Workspace contains all published packages [INV-PKGTOP-001]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml`, `packages/*/pyproject.toml` (`requires-python = ">=3.12"`)

The uv workspace SHALL contain the browser-facing core, server rendering, CLI and build tools, testing utilities, the pure-Python data client, and the CPython server data glue, each requiring Python `>=3.12`. Every workspace package SHALL use workspace sources for inter-package dependencies.

#### Scenario: [Contract] Workspace structure is discoverable

- **WHEN** a developer navigates the repository root
- **THEN** each of the six package directories SHALL contain its own project file with `requires-python = ">=3.12"` and a source directory

#### Scenario: [Contract] Workspace resolution installs all members

- **WHEN** workspace synchronization is run from the repository root
- **THEN** all workspace packages SHALL resolve through workspace sources

### Requirement: CLI package depends on core, server, and web-server stack [INV-PKGTOP-004]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-cli/pyproject.toml` (`inspect` and `lock` extras), `packages/webcompy-cli/src/webcompy_cli/_inspect.py`

The CLI package SHALL depend on the core package, the server package, the ASGI framework, the application server, SSE streaming helpers, and async file utilities. Browser automation SHALL be an optional dependency confined to the inspect extra. The packaging library SHALL be an optional dependency confined to the lock extra.

#### Scenario: [Contract] Installing the CLI package pulls the web-server stack

- **WHEN** a user installs the CLI package without extras
- **THEN** the core, server, ASGI framework, application server, SSE helpers, and async file utilities SHALL be installed

#### Scenario: [Contract] Inspect without browser automation fails with guidance

- **WHEN** browser automation is not installed and the inspect command runs
- **THEN** start and generate SHALL work normally
- **AND** inspect SHALL fail with a non-zero exit code and stderr guidance to install Playwright

### Requirement: Each package has distinct public API boundaries [INV-PKGTOP-006]

- **Boundary**: `contract`
- **Scope**: `packages/*/src/*/__init__.py`, `packages/webcompy-data/src/webcompy_data/testing.py`, `packages/webcompy-data-server/src/webcompy_data_server/testing.py`

Each of the six workspace packages SHALL confine its public exports to its layer boundary.

| Package | Public boundary |
|---|---|
| `webcompy` | Browser runtime and shared abstractions |
| `webcompy-server` | Server ports and HTML generation |
| `webcompy-cli` | ASGI factories, runners, SSG, config, inspect, lockfile |
| `webcompy-testing` | Test renderer, fake ports, scope helpers, ASGI test helpers |
| `webcompy-data` | Query/mutation contracts, caches, hooks, SQLite sync, data fakes |
| `webcompy-data-server` | Connection config, secrets, connectors, server cache, plugin, fakes |

#### Scenario: [Contract] Core does not expose server-only symbols

- **WHEN** a developer imports top-level core names in a browser environment
- **THEN** build configuration, ASGI factories, the test renderer, data-server connectors, and the server DOM port SHALL NOT be importable from the core

#### Scenario: [Contract] Server ports expose virtual DOM nodes

- **WHEN** a developer imports virtual DOM node and event classes from server ports
- **THEN** both classes SHALL be importable
