# package-topology-invariants Specification

## Purpose

Permanent package-topology invariants for the six-package uv workspace: the browser-facing core carries zero third-party runtime dependencies, each satellite package declares only its verified dependency set, and core extras install stack subsets in lockstep without a separate meta-package.

## Requirements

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

### Requirement: Core package has zero external dependencies [INV-PKGTOP-002]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/pyproject.toml` (`[project].dependencies` absent)

The core package SHALL have no runtime dependencies beyond the Python standard library. It SHALL NOT depend on web-server, HTTP-client, streaming, async-file, or HTML-parsing third-party packages.

#### Scenario: [Contract] Installing core alone needs only the standard library

- **WHEN** a user installs the core package alone
- **THEN** only standard-library packages SHALL be installed
- **AND** importing the core package SHALL succeed

#### Scenario: [Contract] Core imports resolve in the browser

- **WHEN** the Direct Pyodide host loads the core package through the host manifest
- **THEN** core submodule imports SHALL resolve without server-only dependencies

### Requirement: Server package depends on core, HTTP client, ASGI, and async bridge [INV-PKGTOP-003]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/pyproject.toml` (`dependencies`)

The server package SHALL depend on the core package, an HTTP client, the ASGI framework, and the async bridge used for server rendering. It SHALL NOT depend on the development web server, SSE streaming helpers, async file utilities, or browser automation.

#### Scenario: [Contract] Installing the server package pulls its verified set

- **WHEN** a user installs the server package
- **THEN** the core, HTTP client, ASGI framework, and async bridge SHALL be installed
- **AND** the development web server and browser automation SHALL NOT be installed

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

### Requirement: Testing package depends on core, server, ASGI, and HTML parsing [INV-PKGTOP-005]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-testing/pyproject.toml` (`dependencies`)

The testing package SHALL depend on the core package, the server package, the ASGI framework, and the HTML parsing library.

#### Scenario: [Contract] Installing the testing package pulls its verified set

- **WHEN** a user installs the testing package
- **THEN** the core, server, ASGI framework, and HTML parsing library SHALL be installed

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

### Requirement: Core provides extras for installing other packages [INV-PKGTOP-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/pyproject.toml` (`[project.optional-dependencies]`)

The core package SHALL define extras for the server, CLI, testing, data, and data-server packages, plus a full extra installing all five satellite packages in lockstep. Installing the core without extras SHALL install only the core.

#### Scenario: [Contract] Full extra installs the whole stack

- **WHEN** a user installs the core with the full extra
- **THEN** all five satellite packages SHALL be installed in lockstep with the core
- **AND** dev server startup, the test renderer, server virtual DOM, data contracts, and the data server plugin SHALL all work

#### Scenario: [Contract] Server extra installs only the server package

- **WHEN** a user installs the core with the server extra
- **THEN** only the server package and core SHALL be installed

#### Scenario: [Contract] CLI and testing extras install transitively

- **WHEN** a user installs the core with the CLI extra or the testing extra
- **THEN** the CLI or testing package SHALL be installed with the server package transitively

#### Scenario: [Contract] Data extras install only their packages

- **WHEN** a user installs the core with the data extra
- **THEN** only the data client and core SHALL be installed without server, CLI, testing, or database drivers

#### Scenario: [Contract] Data-server extra installs lockstep satellites

- **WHEN** a user installs the core with the data-server extra
- **THEN** the data-server package with core, server, and data SHALL be installed without CLI or testing

### Requirement: Data client depends only on core and the standard library [INV-PKGTOP-008]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-data/pyproject.toml` (`dependencies`), lazy `sqlite3` import in `SqliteWorkerConnection`

The data client SHALL declare only the lockstep core package in its base dependencies with zero third-party runtime dependencies. SQLite SHALL be imported lazily only when a SQLite worker connection opens, so browser bundles carry no installer overhead for the data client.

#### Scenario: [Contract] Data client import pulls no third-party packages

- **WHEN** a user installs the data client and imports it
- **THEN** no third-party packages beyond the core and standard library SHALL be required
- **AND** SQLite SHALL remain unimported until a worker connection opens

### Requirement: Data-server depends only on lockstep packages with an arrow extra [INV-PKGTOP-009]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-data-server/pyproject.toml` (`arrow` extra)

The data-server package SHALL declare only lockstep core, server, and data packages in base dependencies with zero third-party database drivers. The arrow library SHALL be confined to an optional extra.

#### Scenario: [Contract] Base data-server install pulls no database drivers

- **WHEN** a user installs the data-server package without extras
- **THEN** core, server, and data SHALL be installed while ORM, warehouse, and arrow libraries SHALL NOT be installed
