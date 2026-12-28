## MODIFIED Requirements

### Requirement: Per-app and DI-provided state replaces module-level singletons [INV-ARCH-004]

- **Boundary**: `contract`
- **Scope**: `RouterView._instance`, `_default_component_store`, `_root_di_scope`, `Router._instance`, `Component._head_props`, `_app_di_scope`, `_app_instance`

Framework code SHALL use dependency injection and head elements for app-scoped state instead of module-level singletons. Removed singleton registries SHALL NOT return. The two module-level browser fallbacks SHALL remain only for host callbacks where context variables do not propagate.

#### Scenario: [Contract] Head state is per application

- **WHEN** an application is created
- **THEN** it SHALL create head property storage in application dependency injection
- **AND** it SHALL initialize its head element without class-level shared head properties

#### Scenario: [Contract] Two applications keep independent state

- **WHEN** two applications exist in one process
- **THEN** each SHALL have its own component store, head storage, head element, DI scope, and `webcompy.css` Critical CSS collection

### Requirement: Top-level imports resolve lazily via PEP 562 [INV-ARCH-012]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (`_SUBMODULES`, `_LAZY_ATTRS`, `__getattr__`)

Top-level exports (`css`, `data`, `ui`, `files`, `storage`) SHALL resolve lazily via PEP 562 hooks backed by type-checking imports. Importing `webcompy` SHALL NOT eagerly import unused subsystems or `sqlite3`. Accessing exports caches them without circular imports, and `dir()` lists all exports.

#### Scenario: [Contract] Importing the package avoids eager subsystem loading

- **WHEN** application startup imports the top-level package without referencing optional subsystems such as `webcompy.css` or `webcompy.data`
- **THEN** those submodules and `sqlite3` SHALL NOT be loaded as a side effect
