## MODIFIED Requirements

### Requirement: The workspace shall contain four packages

The uv workspace under `packages/` SHALL contain `webcompy` (browser-facing core), `webcompy-server` (server-side rendering and RPC), `webcompy-cli` (command-line and build tools), `webcompy-testing` (test utilities), and `webcompy-data` (pure-Python declarative data contracts, SWR cache, and `SqliteWorkerConnection`), all resolved via `{ workspace = true }` sources.

#### Scenario: Workspace structure discovery

- **WHEN** a developer navigates the repository root
- **THEN** `packages/webcompy/`, `packages/webcompy-server/`, `packages/webcompy-cli/`, `packages/webcompy-testing/`, and `packages/webcompy-data/` SHALL each contain their own `pyproject.toml` and `src/` directory

#### Scenario: uv workspace resolution

- **WHEN** `uv sync` is run from the workspace root
- **THEN** all workspace packages SHALL be resolved and their dependencies installed using `{ workspace = true }` sources

### Requirement: Core shall provide extras for installing other packages

`packages/webcompy/pyproject.toml` SHALL define `[project.optional-dependencies]` extras: `server` (`webcompy-server`), `cli` (`webcompy-cli`), `testing` (`webcompy-testing`), `data` (`webcompy-data`), and `full` (installing `webcompy-server`, `webcompy-cli`, `webcompy-testing`, and `webcompy-data`). Installing `webcompy` without extras SHALL install only `webcompy` core.

#### Scenario: Installing full stack via extras

- **WHEN** a user runs `pip install webcompy[full]`
- **THEN** `webcompy-server`, `webcompy-cli`, `webcompy-testing`, and `webcompy-data` SHALL be installed

#### Scenario: Installing server subset via extras

- **WHEN** a user runs `pip install webcompy[server]`
- **THEN** only `webcompy-server` and `webcompy` core SHALL be installed (not `webcompy-cli`, `webcompy-testing`, or `webcompy-data`)

#### Scenario: Installing data subset via extras

- **WHEN** a user runs `pip install webcompy[data]`
- **THEN** only `webcompy-data` and `webcompy` core SHALL be installed (not `webcompy-server`, `webcompy-cli`, or `webcompy-testing`)

## ADDED Requirements

### Requirement: webcompy-data package SHALL depend strictly on webcompy core and the Python standard library

`packages/webcompy-data` SHALL declare only `webcompy==<version>` in `[project].dependencies` with zero third-party PyPI runtime dependencies, and SHALL import `sqlite3` lazily only inside `SqliteWorkerConnection` so `webcompy-cli` bundles `webcompy_data` into pure-Python browser and worker `.whl`/`.zip` archives with zero `micropip` overhead.

#### Scenario: Installing and importing webcompy-data pulls zero third-party dependencies

- **WHEN** a user installs `webcompy-data` and runs `import webcompy_data`
- **THEN** no third-party packages beyond `webcompy` and the Python standard library SHALL be required and `sqlite3` SHALL remain unimported until a `SqliteWorkerConnection` opens
