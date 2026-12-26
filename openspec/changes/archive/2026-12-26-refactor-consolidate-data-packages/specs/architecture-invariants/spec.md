## MODIFIED Requirements

### Requirement: Top-level imports resolve lazily via PEP 562 [INV-ARCH-012]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (`_SUBMODULES`, `_LAZY_ATTRS`, `__getattr__`)

Top-level package exports, including `data`, `ui`, `files`, and `storage`, SHALL resolve lazily through PEP 562 module hooks backed by type-checking-only imports. Importing the top-level package SHALL NOT eagerly import unused subsystems or `sqlite3`. Accessing any exported symbol SHALL cache it without circular-import failures, and `dir()` SHALL list every export.

#### Scenario: [Contract] Importing the package avoids eager subsystem loading

- **WHEN** application startup imports the top-level package without referencing optional subsystems such as `webcompy.data`
- **THEN** those submodules and `sqlite3` SHALL NOT be loaded as a side effect
