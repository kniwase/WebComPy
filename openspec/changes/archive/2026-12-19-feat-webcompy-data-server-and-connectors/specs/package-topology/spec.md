## MODIFIED Requirements

### Requirement: The workspace shall contain all published packages

The uv workspace under `packages/` SHALL contain `webcompy` (browser-facing core), `webcompy-server` (server-side rendering and RPC), `webcompy-cli` (command-line and build tools), `webcompy-testing` (test utilities), `webcompy-data` (pure-Python data contracts, SWR cache, and `SqliteWorkerConnection`), and `webcompy-data-server` (CPython server data glue, caching, and PEP 249 / async client adapters), all using `{ workspace = true }` sources.

#### Scenario: Workspace structure discovery

- **WHEN** a developer navigates the repository root
- **THEN** `packages/webcompy/`, `packages/webcompy-server/`, `packages/webcompy-cli/`, `packages/webcompy-testing/`, `packages/webcompy-data/`, and `packages/webcompy-data-server/` SHALL each contain their own `pyproject.toml` and `src/` directory

#### Scenario: uv workspace resolution

- **WHEN** `uv sync` is run from the workspace root
- **THEN** all workspace packages SHALL be resolved and their dependencies installed using `{ workspace = true }` sources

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

## ADDED Requirements

### Requirement: webcompy-data-server package SHALL depend only on lockstep core, server, and data packages with an optional arrow extra

`packages/webcompy-data-server` SHALL declare only lockstep `webcompy`, `webcompy-server`, and `webcompy-data` in base `[project].dependencies` with zero third-party database driver dependencies, exposing only `[project.optional-dependencies]` extra `arrow = ["pyarrow>=17.0"]`.

#### Scenario: Base webcompy-data-server install pulls zero third-party database drivers

- **WHEN** a user runs `pip install webcompy-data-server` without extras
- **THEN** `webcompy`, `webcompy-server`, and `webcompy-data` SHALL be installed while `sqlalchemy`, `duckdb`, `snowflake-connector-python`, and `pyarrow` SHALL NOT be installed
