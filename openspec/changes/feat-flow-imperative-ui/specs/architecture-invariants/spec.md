## MODIFIED Requirements

### Requirement: Top-level imports resolve lazily via PEP 562 [INV-ARCH-012]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (`_SUBMODULES`, `_LAZY_ATTRS`, `__getattr__`)

Top-level exports (`css`, `data`, `flow`, `ui`, `files`, `storage`) SHALL resolve lazily via PEP 562 hooks backed by type-checking imports. Importing `webcompy` SHALL NOT eagerly import unused subsystems or `sqlite3`. Accessing exports caches them without circular imports, and `dir()` lists all exports.

#### Scenario: [Contract] Importing the package avoids eager subsystem loading

- **WHEN** application startup imports the top-level package without referencing optional subsystems such as `webcompy.css`, `webcompy.flow`, or `webcompy.data`
- **THEN** those submodules and `sqlite3` SHALL NOT be loaded as a side effect
