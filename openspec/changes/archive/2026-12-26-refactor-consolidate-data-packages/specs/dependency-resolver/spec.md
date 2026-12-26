## ADDED Requirements

### Requirement: Server-only workspace packages in the four-package topology SHALL be rejected in browser or worker dependencies [REQ-DEPRES-012]

- **Boundary**: `api`

Server-only distributions `webcompy-server`, `webcompy-cli`, and `webcompy-testing`, normalized across `-`, `_`, and `.`, SHALL be rejected when declared in browser or worker dependencies or reached transitively, with a diagnostic error naming the disallowed package and directing client data usage to `webcompy.data`.

#### Scenario: [API] Rejecting webcompy-server from browser or worker dependency lists

- **WHEN** a build configuration or worker declares `webcompy-server` or `webcompy_server`
- **THEN** classification SHALL report an error stating the package is server-only CPython and directing client code to `webcompy.data`

### Requirement: Worker archives SHALL exclude webcompy.ui modules when the worker does not import webcompy.ui [REQ-DEPRES-013]

- **Boundary**: `contract`

When packaging a `webcompy` archive for a worker bundle, the bundler SHALL statically inspect AST imports of the worker entrypoint and its reachable local modules for `import webcompy.ui`, `from webcompy.ui ...`, and `from webcompy import ui`. When none match (ignoring lazy top-level `webcompy` package exports), all `webcompy/ui/` entries SHALL be omitted; otherwise they SHALL be retained.

#### Scenario: [Contract] Non-UI worker archive omits webcompy.ui

- **WHEN** a worker script and its reachable local modules import only `webcompy.data` (and `import webcompy`) without referencing `webcompy.ui`
- **THEN** the generated worker archive SHALL contain `webcompy/data/` modules and SHALL NOT contain `webcompy/ui/` entries

#### Scenario: [Contract] UI-referencing worker archive preserves webcompy.ui

- **WHEN** a worker script or a reachable local module imports `webcompy.ui` via `import webcompy.ui`, `from webcompy.ui import ...`, or `from webcompy import ui`
- **THEN** the generated worker archive SHALL include `webcompy/ui/` entries

## REMOVED Requirements

### Requirement: Server-only workspace packages SHALL be rejected when declared in browser or worker dependencies [REQ-DEPRES-011]
**Reason**: Replaced by `REQ-DEPRES-012` after removing `webcompy-data-server` from the workspace.
**Migration**: Reject `webcompy-server`, `webcompy-cli`, and `webcompy-testing` and direct client code to `webcompy.data`.
