# Meta Package Extras

## Purpose

The `webcompy` core package provides `[project.optional-dependencies]` extras so users can install the full WebComPy stack or subsets with a single `pip install` command. This replaces the need for a separate meta-package.

## Requirements

### Requirement: webcompy[full] shall install all packages

`pip install webcompy[full]` SHALL install `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, and `webcompy-data-server` in lockstep with `webcompy` core.

#### Scenario: One-command full install

- **WHEN** a user runs `pip install webcompy[full]`
- **THEN** `python -m webcompy start --dev`, `from webcompy_testing import TestRenderer`, `from webcompy_server.ports import VirtualDOMNode`, `from webcompy_data import QueryContract`, and `from webcompy_data_server import DataServerPlugin` SHALL all work

### Requirement: webcompy[server] shall install server package

`pip install webcompy[server]` SHALL install only `webcompy-server` (not `webcompy-cli` or `webcompy-testing`).

#### Scenario: Server-only install
- **WHEN** a user runs `pip install webcompy[server]`
- **THEN** `webcompy-server` SHALL be installed
- **AND** `webcompy-cli` and `webcompy-testing` SHALL NOT be installed

### Requirement: webcompy[cli] shall install CLI package

`pip install webcompy[cli]` SHALL install `webcompy-cli`, which transitively installs `webcompy-server`.

#### Scenario: CLI install
- **WHEN** a user runs `pip install webcompy[cli]`
- **THEN** `webcompy-cli` SHALL be installed
- **AND** `python -m webcompy start` SHALL work

### Requirement: webcompy[testing] shall install testing package

`pip install webcompy[testing]` SHALL install `webcompy-testing`, which transitively installs `webcompy-server`.

#### Scenario: Testing install
- **WHEN** a user runs `pip install webcompy[testing]`
- **THEN** `webcompy-testing` SHALL be installed
- **AND** `from webcompy_testing import TestRenderer` SHALL work

### Requirement: webcompy[data] SHALL install the pure-Python data client package

`pip install webcompy[data]` SHALL install only `webcompy-data` (and `webcompy` core) without pulling `webcompy-server`, `webcompy-cli`, `webcompy-testing`, or any external database drivers.

#### Scenario: Data-only client extra install

- **WHEN** a user runs `pip install webcompy[data]`
- **THEN** `webcompy-data` SHALL be installed and `webcompy-server`, `webcompy-cli`, and `webcompy-testing` SHALL NOT be installed

### Requirement: webcompy[data-server] SHALL install the CPython server data package and transitive dependencies

`pip install webcompy[data-server]` SHALL install `webcompy-data-server`, which transitively installs `webcompy`, `webcompy-server`, and `webcompy-data` without pulling `webcompy-cli`, `webcompy-testing`, or optional third-party database C drivers.

#### Scenario: Server data extra install

- **WHEN** a user runs `pip install webcompy[data-server]`
- **THEN** `webcompy-data-server`, `webcompy-data`, and `webcompy-server` SHALL be installed and `webcompy-cli` and `webcompy-testing` SHALL NOT be installed
