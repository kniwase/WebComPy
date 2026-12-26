## MODIFIED Requirements

### Requirement: Workspace contains all published packages [INV-PKGTOP-001]

- **Boundary**: `contract`
- **Scope**: `pyproject.toml`, `packages/*/pyproject.toml` (`requires-python = ">=3.12"`)

The uv workspace SHALL contain exactly four published packages: `webcompy` (including `webcompy.data`), `webcompy-server` (including `webcompy_server.data`), `webcompy-cli`, and `webcompy-testing`, each requiring Python `>=3.12` and using workspace sources for inter-package dependencies.

#### Scenario: [Contract] Workspace structure is discoverable

- **WHEN** a developer navigates the repository root
- **THEN** each of the four package directories SHALL contain its own project file with `requires-python = ">=3.12"` and a source directory

#### Scenario: [Contract] Workspace resolution installs all members

- **WHEN** workspace synchronization is run from the repository root
- **THEN** all four workspace packages SHALL resolve through workspace sources

### Requirement: Core package has zero external dependencies [INV-PKGTOP-002]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/pyproject.toml` (`[project].dependencies` absent), `packages/webcompy/src/webcompy/data`

The core package, including its `webcompy.data` subpackage, SHALL have no runtime dependencies beyond the Python standard library. It SHALL NOT depend on web-server, HTTP-client, streaming, async-file, or HTML-parsing third-party packages.

#### Scenario: [Contract] Installing core alone needs only the standard library

- **WHEN** a user installs the core package alone
- **THEN** only standard-library packages SHALL be installed
- **AND** importing `webcompy` and `webcompy.data` SHALL succeed

#### Scenario: [Contract] Core imports resolve in the browser

- **WHEN** the Direct Pyodide host loads the core package through the host manifest
- **THEN** core and `webcompy.data` submodule imports SHALL resolve without server-only dependencies

### Requirement: Server package depends on core, HTTP client, ASGI, and async bridge [INV-PKGTOP-003]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/pyproject.toml` (`dependencies`, `optional-dependencies.arrow`), `packages/webcompy-server/src/webcompy_server/data`

The server package SHALL contain `webcompy_server.data`, SHALL depend on the core package, an HTTP client, the ASGI framework, and the async bridge, and SHALL expose an optional `arrow` extra specifying `pyarrow>=17.0` without placing `pyarrow` in core dependencies.

#### Scenario: [Contract] Installing the server package pulls its verified set

- **WHEN** a user installs the server package without extras
- **THEN** the core, HTTP client, ASGI framework, and async bridge SHALL be installed
- **AND** the development web server, browser automation, and `pyarrow` SHALL NOT be installed

#### Scenario: [Contract] Server package exposes optional arrow extra

- **WHEN** `packages/webcompy-server/pyproject.toml` is parsed
- **THEN** `project.optional-dependencies.arrow` SHALL include `pyarrow>=17.0`

### Requirement: Each package has distinct public API boundaries [INV-PKGTOP-006]

- **Boundary**: `contract`
- **Scope**: `packages/*/src/*/__init__.py`

Each of the four workspace packages SHALL confine public exports to its layer: `webcompy` (runtime, `webcompy.ui`, `webcompy.data`), `webcompy-server` (server ports, HTML, `webcompy_server.data`), `webcompy-cli` (ASGI, SSG, config, inspect, lockfile), and `webcompy-testing` (renderer, fakes, helpers).

#### Scenario: [Contract] Core does not expose server-only symbols

- **WHEN** a developer imports top-level core names in a browser environment
- **THEN** build configuration, ASGI factories, the test renderer, `webcompy_server.data` connectors, and the server DOM port SHALL NOT be importable from the core

#### Scenario: [Contract] Server ports expose virtual DOM nodes

- **WHEN** a developer imports virtual DOM node and event classes from server ports
- **THEN** both classes SHALL be importable

## ADDED Requirements

### Requirement: Core provides extras for installing satellite packages and arrow support [INV-PKGTOP-010]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/pyproject.toml` (`[project.optional-dependencies]`)

The core package SHALL define optional extras `server`, `cli`, `testing`, `arrow`, and `all` pinned to the lockstep workspace version. Installing `webcompy` without extras SHALL install only the core package.

#### Scenario: [Contract] Core optional extras cover server, cli, testing, arrow, and all

- **WHEN** `packages/webcompy/pyproject.toml` optional dependencies are inspected
- **THEN** `server`, `cli`, `testing`, `arrow`, and `all` extras SHALL be declared with lockstep pins

## REMOVED Requirements

### Requirement: Core provides extras for installing other packages [INV-PKGTOP-007]
**Reason**: Replaced by `INV-PKGTOP-010` after consolidating `webcompy-data` and `webcompy-data-server` into `webcompy` and `webcompy-server`.
**Migration**: Install `webcompy[server]`, `webcompy[cli]`, `webcompy[testing]`, `webcompy[arrow]`, or `webcompy[all]`.

### Requirement: Data client depends only on core and the standard library [INV-PKGTOP-008]
**Reason**: Absorbed into `webcompy.data` and covered by `INV-PKGTOP-002`.
**Migration**: Import client data APIs from `webcompy.data` instead of `webcompy_data`.

### Requirement: Data-server depends only on lockstep packages with an arrow extra [INV-PKGTOP-009]
**Reason**: Absorbed into `webcompy_server.data` and covered by `INV-PKGTOP-003`.
**Migration**: Import server data APIs from `webcompy_server.data` and install `webcompy-server[arrow]` or `webcompy[arrow]`.
