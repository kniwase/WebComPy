## MODIFIED Requirements

### Requirement: webcompy[full] shall install all packages

`pip install webcompy[full]` SHALL install `webcompy-server`, `webcompy-cli`, `webcompy-testing`, and `webcompy-data` in lockstep with `webcompy` core.

#### Scenario: One-command full install

- **WHEN** a user runs `pip install webcompy[full]`
- **THEN** `python -m webcompy start --dev`, `from webcompy_testing import TestRenderer`, `from webcompy_server.ports import VirtualDOMNode`, and `from webcompy_data import QueryContract, use_query` SHALL all work

## ADDED Requirements

### Requirement: webcompy[data] SHALL install the pure-Python data client package

`pip install webcompy[data]` SHALL install only `webcompy-data` (and `webcompy` core) without pulling `webcompy-server`, `webcompy-cli`, `webcompy-testing`, or any external database drivers.

#### Scenario: Data-only client extra install

- **WHEN** a user runs `pip install webcompy[data]`
- **THEN** `webcompy-data` SHALL be installed and `webcompy-server`, `webcompy-cli`, and `webcompy-testing` SHALL NOT be installed
