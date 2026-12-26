# package-topology-invariants Specification

## Purpose

Permanent package-topology invariants for the four-package uv workspace: the browser-facing core (including lazy `webcompy.data`) carries zero third-party runtime dependencies, each satellite package (including `webcompy-server` with `webcompy_server.data` and optional `arrow` extra) declares only its verified dependency set, and core extras install stack subsets in lockstep without a separate meta-package.

## Requirements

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
- **Scope**: `packages/*/src/*/__init__.py`

Each of the four workspace packages SHALL confine public exports to its layer: `webcompy` (runtime, `webcompy.ui`, `webcompy.data`), `webcompy-server` (server ports, HTML, `webcompy_server.data`), `webcompy-cli` (ASGI, SSG, config, inspect, lockfile), and `webcompy-testing` (renderer, fakes, helpers).

#### Scenario: [Contract] Core does not expose server-only symbols

- **WHEN** a developer imports top-level core names in a browser environment
- **THEN** build configuration, ASGI factories, the test renderer, `webcompy_server.data` connectors, and the server DOM port SHALL NOT be importable from the core

#### Scenario: [Contract] Server ports expose virtual DOM nodes

- **WHEN** a developer imports virtual DOM node and event classes from server ports
- **THEN** both classes SHALL be importable

### Requirement: Core provides extras for installing satellite packages and arrow support [INV-PKGTOP-010]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/pyproject.toml` (`[project.optional-dependencies]`)

The core package SHALL define optional extras `server`, `cli`, `testing`, `arrow`, and `all` pinned to the lockstep workspace version. Installing `webcompy` without extras SHALL install only the core package.

#### Scenario: [Contract] Core optional extras cover server, cli, testing, arrow, and all

- **WHEN** `packages/webcompy/pyproject.toml` optional dependencies are inspected
- **THEN** `server`, `cli`, `testing`, `arrow`, and `all` extras SHALL be declared with lockstep pins
