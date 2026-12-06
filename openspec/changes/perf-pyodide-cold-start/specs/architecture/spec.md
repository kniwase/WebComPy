# Spec Delta

## MODIFIED Requirements

### Requirement: Python packages shall be delivered to the browser via wheels

The framework SHALL package only `webcompy` core, user app code, and browser dependencies (excluding server-only packages) without a JavaScript build step. When `pyodide_package_names` is empty, it SHALL deliver deterministic content-hashed `.zip` archives via PyScript `py-config.files` so `micropip` is skipped. When `pyodide_package_names` is non-empty, it SHALL deliver PEP 427 `.whl` wheels via `py-config.packages`. Both paths SHALL support `bundled` and `split` modes without `_BROWSER_ONLY_EXCLUDE`.

#### Scenario: Loading an application in the browser
- **WHEN** a user opens a WebComPy application built with `.whl` packaging in their browser
- **THEN** PyScript SHALL load a single bundled `.whl` (or split framework/app `.whl`s) containing only `webcompy` core and the application
- **AND** both `import webcompy` and the application import SHALL work
- **AND** no custom JavaScript build step or `typing_extensions` dependency SHALL be required
- **AND** no server-only packages (`webcompy-server`, `webcompy-cli`, `webcompy-testing`) SHALL be included

#### Scenario: Loading an application without external Pyodide packages in the browser
- **WHEN** a user opens a WebComPy application whose build has empty `pyodide_package_names`
- **THEN** the generated page SHALL configure PyScript `files` with content-hashed `.zip` archive(s) containing only `webcompy` core, the application, and bundled pure-Python dependencies
- **AND** `py-config.packages` SHALL be omitted so `micropip` is not loaded
- **AND** both `import webcompy` and the application import SHALL work without server-only packages (`webcompy-server`, `webcompy-cli`, `webcompy-testing`)

#### Scenario: Loading an application with external Pyodide packages in the browser
- **WHEN** a user opens a WebComPy application whose build specifies non-empty `pyodide_package_names`
- **THEN** PyScript SHALL load PEP 427 `.whl` wheel archive(s) alongside the external package specifications via `py-config.packages`
- **AND** both `import webcompy` and the application import SHALL work without server-only packages

## ADDED Requirements

### Requirement: Top-level webcompy package imports shall resolve lazily via PEP 562

`packages/webcompy/src/webcompy/__init__.py` SHALL resolve exports lazily via PEP 562 `__getattr__` and `__dir__` backed by `if TYPE_CHECKING:` static imports rather than eagerly importing every subsystem on `import webcompy`. Accessing any symbol or submodule in `webcompy.__all__` SHALL cache into module globals without circular-import regressions, and static type checking, docstring checks, and API surface extraction SHALL retain full `webcompy.__all__` coverage.

#### Scenario: Importing top-level webcompy avoids eager loading of unused subsystems
- **WHEN** application startup executes `import webcompy` or `from webcompy import WebComPyAppConfig` without referencing optional subsystems such as `rpc`, `realtime`, `forms`, `storage`, or `ajax`
- **THEN** those unreferenced submodules SHALL NOT be loaded into `sys.modules` as a side effect of importing `webcompy`

#### Scenario: Public exports, dir(), and standalone submodule imports stay compatible
- **WHEN** caller code accesses every attribute listed in `webcompy.__all__`, calls `dir(webcompy)`, or imports any `webcompy.<submodule>` directly in an isolated Python process
- **THEN** every export SHALL resolve to the expected object, `dir(webcompy)` SHALL include all names in `webcompy.__all__`, and no `ImportError` caused by circular initialization order SHALL occur
