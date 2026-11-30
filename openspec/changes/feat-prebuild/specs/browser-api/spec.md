# Spec Delta

## MODIFIED Requirements

### Requirement: The framework shall detect the browser environment at import time
The framework SHALL compute `IS_EMSCRIPTEN: Final[bool]` once at import time from `platform.system() == "Emscripten"`, and SHALL compute `ENVIRONMENT: Final[Literal["pyscript", "other"]]` as `"pyscript"` only when `IS_EMSCRIPTEN` is `True` and `importlib.util.find_spec("pyscript") is not None`, and `"other"` otherwise. `IS_EMSCRIPTEN` SHALL distinguish runtimes running on Emscripten/Pyodide WebAssembly (which cannot block event loops with `nest_asyncio2` or spawn OS threads) from non-PyScript environments, while `ENVIRONMENT == "pyscript"` SHALL indicate an active PyScript browser runtime with DOM/window APIs.

#### Scenario: Running in the browser via PyScript
- **WHEN** the application runs in PyScript/Emscripten (`platform.system() == "Emscripten"` and `pyscript` is importable)
- **THEN** `IS_EMSCRIPTEN` SHALL equal `True`
- **AND** `ENVIRONMENT` SHALL equal `"pyscript"`
- **AND** `browser` SHALL be a proxy object providing access to browser APIs

#### Scenario: Running on a standard Python server
- **WHEN** the application runs on a standard Python interpreter (`platform.system() != "Emscripten"`)
- **THEN** `IS_EMSCRIPTEN` SHALL equal `False`
- **AND** `ENVIRONMENT` SHALL equal `"other"`
- **AND** `browser` SHALL be `None`

#### Scenario: Running on server-side Emscripten/Pyodide without PyScript (e.g., Cloudflare Workers Python)
- **WHEN** the application runs on an Emscripten/Pyodide server runtime where `platform.system() == "Emscripten"` and `pyscript` is not importable
- **THEN** `IS_EMSCRIPTEN` SHALL equal `True`
- **AND** `ENVIRONMENT` SHALL equal `"other"`
- **AND** `browser` SHALL be `None` without attempting to import `pyscript`
- **AND** components and SSR rendering SHALL take server-side code paths rather than browser hydration/DOM paths
