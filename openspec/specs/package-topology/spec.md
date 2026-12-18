# Package Topology

## Purpose

WebComPy is split into six independently-installable packages under a uv workspace, enabling each component to carry only its own dependencies. This separation allows the browser-facing core to be published to PyPI as a zero-dependency package suitable for PyScript's `py-config.packages` consumption, while server-side rendering, CLI tooling, testing utilities, the data client, and the server data glue layer remain installable on demand.

## Requirements

### Requirement: The workspace shall contain all published packages

The uv workspace under `packages/` SHALL contain `webcompy` (browser-facing core), `webcompy-server` (server-side rendering and RPC), `webcompy-cli` (command-line and build tools), `webcompy-testing` (test utilities), `webcompy-data` (pure-Python data contracts, SWR cache, and `SqliteWorkerConnection`), and `webcompy-data-server` (CPython server data glue, caching, and PEP 249 / async client adapters), all using `{ workspace = true }` sources.

#### Scenario: Workspace structure discovery

- **WHEN** a developer navigates the repository root
- **THEN** `packages/webcompy/`, `packages/webcompy-server/`, `packages/webcompy-cli/`, `packages/webcompy-testing/`, `packages/webcompy-data/`, and `packages/webcompy-data-server/` SHALL each contain their own `pyproject.toml` and `src/` directory

#### Scenario: uv workspace resolution

- **WHEN** `uv sync` is run from the workspace root
- **THEN** all workspace packages SHALL be resolved and their dependencies installed using `{ workspace = true }` sources

### Requirement: Core package shall have zero external dependencies

The `webcompy` core package SHALL have no runtime dependencies beyond the Python standard library. It SHALL NOT depend on `starlette`, `uvicorn`, `httpx`, `sse-starlette`, `aiofiles`, `beautifulsoup4`, or any other third-party package.

#### Scenario: Installing core alone
- **WHEN** a user runs `pip install webcompy`
- **THEN** only the Python standard library packages SHALL be installed
- **AND** `import webcompy` SHALL succeed without any import errors

#### Scenario: Core import in browser
- **WHEN** PyScript loads `webcompy` via `py-config.packages`
- **THEN** all core imports (`webcompy.signal`, `webcompy.components`, `webcompy.elements`, `webcompy.router`, `webcompy.app`, `webcompy.ui`) SHALL resolve
- **AND** no server-only dependencies SHALL be required

### Requirement: Server package shall depend on core and httpx

The `webcompy-server` package SHALL depend on `webcompy` (core) and `httpx`. It SHALL NOT depend on `starlette`, `uvicorn`, `sse-starlette`, `aiofiles`, or `playwright`.

#### Scenario: Installing server package
- **WHEN** a user runs `pip install webcompy-server`
- **THEN** `webcompy` and `httpx` SHALL be installed as dependencies
- **AND** `starlette` and `uvicorn` SHALL NOT be installed

### Requirement: CLI package shall depend on core, server, and web server dependencies

The `webcompy-cli` package SHALL depend on `webcompy`, `webcompy-server`, `starlette`, `uvicorn`, `sse-starlette`, and `aiofiles`. `playwright` SHALL be an optional dependency (only needed for `inspect` subcommands). `packaging` SHALL be an optional dependency (gracefully degraded when absent).

#### Scenario: Installing CLI package
- **WHEN** a user runs `pip install webcompy-cli`
- **THEN** `webcompy`, `webcompy-server`, `starlette`, `uvicorn`, `sse-starlette`, and `aiofiles` SHALL be installed as dependencies

#### Scenario: CLI without playwright
- **WHEN** `playwright` is not installed
- **THEN** `webcompy start` and `webcompy generate` SHALL work normally
- **AND** `webcompy inspect` SHALL produce a clear error message instructing the user to install `webcompy-cli[inspect]`

### Requirement: Testing package shall depend on core, server, starlette, and beautifulsoup4

The `webcompy-testing` package SHALL depend on `webcompy`, `webcompy-server`, `starlette`, and `beautifulsoup4`.

#### Scenario: Installing testing package
- **WHEN** a user runs `pip install webcompy-testing`
- **THEN** `webcompy`, `webcompy-server`, `starlette`, and `beautifulsoup4` SHALL be installed as dependencies

### Requirement: Each package shall have distinct public API boundaries

Core SHALL export only browser-runtime and shared abstractions: `signal`, `di`, `ports` (ABCs + browser impls), `aio`, `ajax`, `elements`, `components`, `router`, `plugin`, `app`, `ui` (theme, code block, composables), `exception`, `utils`. Server SHALL export server-side port implementations and HTML generation. CLI SHALL export `create_asgi_app`, `run_server`, `generate_static_site`, `discover_config`, `run_inspect`, config classes, and lockfile utilities. Testing SHALL export `TestRenderer`, fake ports, scope helpers, and ASGI utilities.

#### Scenario: Core public API does not expose server-only symbols
- **WHEN** a developer runs `from webcompy import *` in a browser environment
- **THEN** no `WebComPyBuildConfig`, `create_asgi_app`, `TestRenderer`, or `ServerDOMPort` SHALL be importable from `webcompy`

#### Scenario: Server public API exposes VirtualDOM
- **WHEN** a developer runs `from webcompy_server.ports import VirtualDOMNode, VirtualDOMEvent`
- **THEN** both classes SHALL be importable

### Requirement: Core shall provide extras for installing other packages

`packages/webcompy/pyproject.toml` SHALL define `[project.optional-dependencies]` extras: `server` (`webcompy-server`), `cli` (`webcompy-cli`), `testing` (`webcompy-testing`), `data` (`webcompy-data`), `data-server` (`webcompy-data-server`), and `full` (installing `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, and `webcompy-data-server`). Installing `webcompy` without extras SHALL install only `webcompy` core.

#### Scenario: Installing full stack via extras

- **WHEN** a user runs `pip install webcompy[full]`
- **THEN** `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, and `webcompy-data-server` SHALL be installed

#### Scenario: Installing server subset via extras

- **WHEN** a user runs `pip install webcompy[server]`
- **THEN** only `webcompy-server` and `webcompy` core SHALL be installed (not `webcompy-cli`, `webcompy-testing`, `webcompy-data`, or `webcompy-data-server`)

#### Scenario: Installing data subset via extras

- **WHEN** a user runs `pip install webcompy[data]`
- **THEN** only `webcompy-data` and `webcompy` core SHALL be installed (not `webcompy-server`, `webcompy-cli`, `webcompy-testing`, or `webcompy-data-server`)

#### Scenario: Installing data and data-server subsets via extras

- **WHEN** a user runs `pip install webcompy[data-server]`
- **THEN** `webcompy-data-server` (and its lockstep dependencies `webcompy`, `webcompy-server`, and `webcompy-data`) SHALL be installed without `webcompy-cli` or `webcompy-testing`

### Requirement: webcompy-data package SHALL depend strictly on webcompy core and the Python standard library

`packages/webcompy-data` SHALL declare only `webcompy==<version>` in `[project].dependencies` with zero third-party PyPI runtime dependencies, and SHALL import `sqlite3` lazily only inside `SqliteWorkerConnection` so `webcompy-cli` bundles `webcompy_data` into pure-Python browser and worker `.whl`/`.zip` archives with zero `micropip` overhead.

#### Scenario: Installing and importing webcompy-data pulls zero third-party dependencies

- **WHEN** a user installs `webcompy-data` and runs `import webcompy_data`
- **THEN** no third-party packages beyond `webcompy` and the Python standard library SHALL be required and `sqlite3` SHALL remain unimported until a `SqliteWorkerConnection` opens

### Requirement: webcompy-data-server package SHALL depend only on lockstep core, server, and data packages with an optional arrow extra

`packages/webcompy-data-server` SHALL declare only lockstep `webcompy`, `webcompy-server`, and `webcompy-data` in base `[project].dependencies` with zero third-party database driver dependencies, exposing only `[project.optional-dependencies]` extra `arrow = ["pyarrow>=17.0"]`.

#### Scenario: Base webcompy-data-server install pulls zero third-party database drivers

- **WHEN** a user runs `pip install webcompy-data-server` without extras
- **THEN** `webcompy`, `webcompy-server`, and `webcompy-data` SHALL be installed while `sqlalchemy`, `duckdb`, `snowflake-connector-python`, and `pyarrow` SHALL NOT be installed
