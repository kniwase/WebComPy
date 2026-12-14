## MODIFIED Requirements

### Requirement: webcompy[full] shall install all packages

`pip install webcompy[full]` SHALL install `webcompy-server`, `webcompy-cli`, `webcompy-testing`, `webcompy-data`, and `webcompy-data-server` in lockstep with `webcompy` core.

#### Scenario: One-command full install

- **WHEN** a user runs `pip install webcompy[full]`
- **THEN** `python -m webcompy start --dev`, `from webcompy_testing import TestRenderer`, `from webcompy_server.ports import VirtualDOMNode`, `from webcompy_data import QueryContract`, and `from webcompy_data_server import DataServerPlugin` SHALL all work

## ADDED Requirements

### Requirement: webcompy[data-server] SHALL install the CPython server data package and transitive dependencies

`pip install webcompy[data-server]` SHALL install `webcompy-data-server`, which transitively installs `webcompy`, `webcompy-server`, and `webcompy-data` without pulling `webcompy-cli`, `webcompy-testing`, or optional third-party database C drivers.

#### Scenario: Server data extra install

- **WHEN** a user runs `pip install webcompy[data-server]`
- **THEN** `webcompy-data-server`, `webcompy-data`, and `webcompy-server` SHALL be installed and `webcompy-cli` and `webcompy-testing` SHALL NOT be installed
