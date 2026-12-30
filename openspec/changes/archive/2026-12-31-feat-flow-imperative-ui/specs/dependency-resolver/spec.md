## RENAMED Requirements

- FROM: `### Requirement: Worker archives SHALL exclude webcompy.ui modules when the worker does not import webcompy.ui [REQ-DEPRES-013]`
- TO: `### Requirement: Worker archives SHALL exclude webcompy.ui and webcompy.flow modules when unused [REQ-DEPRES-013]`

## MODIFIED Requirements

### Requirement: Worker archives SHALL exclude webcompy.ui and webcompy.flow modules when unused [REQ-DEPRES-013]

- **Boundary**: `contract`

When packaging a `webcompy` archive for a worker, the bundler SHALL inspect AST imports of the entrypoint and reachable local modules for `webcompy.ui` and `webcompy.flow` (ignoring lazy top-level `webcompy` package exports). When neither matches, `webcompy/ui/` and `webcompy/flow/` SHALL be omitted. Workers importing `webcompy.ui` or `webcompy.flow` SHALL use the full framework archive (retaining both `webcompy/ui/` and `webcompy/flow/`).

#### Scenario: [Contract] Non-UI worker archive omits webcompy.ui

- **WHEN** a worker script and its reachable local helper modules import only `webcompy.data` (and `import webcompy`) without referencing `webcompy.ui` or `webcompy.flow`
- **THEN** the generated worker archive SHALL contain `webcompy/data/` modules and SHALL NOT contain `webcompy/ui/` or `webcompy/flow/` entries

#### Scenario: [Contract] UI-referencing worker archive preserves webcompy.ui

- **WHEN** a worker script or a reachable local module imports `webcompy.ui` via `import webcompy.ui`, `from webcompy.ui import ...`, or `from webcompy import ui`
- **THEN** the generated worker archive SHALL include both `webcompy/ui/` and `webcompy/flow/` entries

#### Scenario: [Contract] Flow-referencing worker archive retains webcompy.flow and webcompy.ui

- **WHEN** a worker script or a reachable local module imports `webcompy.flow` via `import webcompy.flow`, `from webcompy.flow import ...`, or `from webcompy import flow`
- **THEN** the generated worker archive SHALL include both `webcompy/flow/` and `webcompy/ui/` entries
