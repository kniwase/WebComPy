## MODIFIED Requirements

### Requirement: The init command shall scaffold a new project [REQ-CLI-003]

- **Boundary**: `api`

`webcompy init [directory]` (and `python -m webcompy init [directory]`) SHALL scaffold `__init__.py`, `app/__init__.py`, `app/app.py`, `app/static/`, and `webcompy_config.py` importing `WebComPyBuildConfig` from `webcompy_cli.config`. Direct zero-argument `init_project()` calls SHALL remain non-interactive.

#### Scenario: [API] Scaffolding a new project

- **WHEN** a developer runs `webcompy init my-app --yes` in an empty temporary directory
- **THEN** exit code SHALL be `0` and `my-app/__init__.py`, `my-app/app/__init__.py`, `my-app/app/app.py`, `my-app/app/static/`, and `my-app/webcompy_config.py` SHALL be created (and `bootstrap.py` SHALL NOT be created)
- **AND** `webcompy_config.py` SHALL contain `from webcompy_cli.config import WebComPyBuildConfig`

#### Scenario: [API] Zero-argument init_project remains backward compatible

- **WHEN** Python code calls `init_project()` with no arguments inside an empty directory
- **THEN** it SHALL scaffold the starter `reactive-view` `showcase` project non-interactively with `app/app.py`, `app/router.py`, `app/static/`, and `webcompy_config.py`

### Requirement: Scaffolded init project components shall use the standard HTML expression DSL and reactive_view [REQ-CLI-052]

- **Boundary**: `api`

Scaffolded components across `elements`, `reactive-view`, and `flow` SHALL contain zero `webcompy.elements.raw` uppercase calls. `elements` SHALL use `webcompy.elements` with `repeat()`/`switch()` and zero `reactive_view` usage; `reactive-view` SHALL use `with reactive_view:`; `flow` SHALL use `@define_flow_component()` and `FlowUI`.

#### Scenario: [API] Scaffolding a project produces standard DSL components that build and render

- **WHEN** a developer runs `webcompy init --style reactive-view --boilerplate showcase --yes` and renders the home, input, FizzBuzz, and 404 routes
- **THEN** every component SHALL construct views via `webcompy.elements` (with `with reactive_view:` on dynamic views) and zero `webcompy.elements.raw` uppercase calls
- **AND** rendering and interactive state updates across all four routes SHALL succeed without errors

#### Scenario: [API] Elements and flow starters obey style boundaries

- **WHEN** a developer runs `webcompy init --style elements --boilerplate showcase --yes` or `webcompy init --style flow --boilerplate showcase --yes`
- **THEN** neither scaffold SHALL contain `webcompy.elements.raw` uppercase calls
- **AND** the `elements` scaffold SHALL contain zero `reactive_view` imports or blocks and SHALL render via CPython SSR
- **AND** the `flow` scaffold SHALL define components with `@define_flow_component()` and `FlowUI` and SHALL render via CPython SSR

## ADDED Requirements

### Requirement: Console script webcompy shall be registered with python -m alias preserved [REQ-CLI-053]

- **Boundary**: `api`

`webcompy-cli` SHALL register the `webcompy` console script pointing to `webcompy.__main__:main`. Top-level CLI help SHALL display `webcompy` as its program name and `inspect` help SHALL display `webcompy inspect`. Invoking `python -m webcompy` SHALL remain fully supported with identical behavior.

#### Scenario: [API] Console script and module alias share identical CLI behavior

- **WHEN** a developer executes `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help`
- **THEN** all three commands SHALL exit `0`
- **AND** top-level help SHALL use program name `webcompy` and `inspect` help SHALL use program name `webcompy inspect`

### Requirement: The init command shall support orthogonal flags, single-file exclusions, and separated --yes/--force [REQ-CLI-054]

- **Boundary**: `api`

`webcompy init [directory]` SHALL accept orthogonal flags with shared `single-file` exclusions: `--style`, `--boilerplate`, `--mode`, `--pyodide-serving`, `--router`, `--pwa`/`--no-pwa`, `--worker`/`--no-worker`, `--pyproject`/`--no-pyproject`, `--port`, `-y`/`--yes`, and `--force`. `--yes` accepts defaults; `--force` allows overwriting.

#### Scenario: [API] Incompatible single-file flag combinations are rejected

- **WHEN** a developer runs `webcompy init --mode single-file --yes` combined with `--pyodide-serving local`, `--router history`, or `--pwa`
- **THEN** the CLI SHALL exit `1` with an error naming the incompatible option and SHALL write no files

#### Scenario: [API] --yes and --force have separate responsibilities and protect pyproject.toml

- **WHEN** target files already exist and a developer runs `webcompy init --yes` without `--force` in a non-TTY environment
- **THEN** the CLI SHALL exit `1` without overwriting any file
- **WHEN** an existing `pyproject.toml` is present and a developer runs `webcompy init --yes --force` without explicit `--pyproject`
- **THEN** existing project files MAY be overwritten while `pyproject.toml` SHALL remain untouched

### Requirement: The init command shall provide a hybrid interactive wizard with 2-layer option descriptions [REQ-CLI-055]

- **Boundary**: `api`

Interactive `webcompy init` SHALL prompt only for omitted, allowed options, ordering styles `Elements`, `Reactive View`, `Flow UI` with none marked recommended (only `Local` Pyodide serving marked recommended). Prompts SHALL show inline hints plus a focused detail pane on ANSI TTYs, with numbered fallback otherwise. Non-TTY omissions exit `1`; `Ctrl+C` restores TTY and exits `130`.

#### Scenario: [API] Hybrid wizard skips supplied flags and filters single-file incompatibilities

- **WHEN** a developer runs `webcompy init my-app --mode single-file` interactively without `--yes`
- **THEN** the wizard SHALL skip directory and mode prompts, skip Pyodide serving (fixing `cdn`), omit `history` from routing options, and hide `PWA` from optional features
- **AND** after scaffolding it SHALL print a summary, mode-specific next steps, and a single-line non-interactive reproduction command

#### Scenario: [API] Non-ANSI fallback, non-TTY rejection, and interrupt restoration

- **WHEN** the prompt runs on a non-ANSI terminal
- **THEN** choices SHALL be displayed as numbered lines with inline hints and parsed by number
- **WHEN** stdin is not a TTY and required options remain omitted without `--yes`
- **THEN** the CLI SHALL exit `1` with an error instructing the user to pass `--yes` or explicit flags
- **WHEN** the user interrupts the prompt with `Ctrl+C`
- **THEN** terminal attributes SHALL be restored and the CLI SHALL exit `130`

### Requirement: Three-layer scaffold composition shall generate valid 3x3 projects with local Pyodide defaults [REQ-CLI-056]

- **Boundary**: `contract`

Generated `webcompy_config.py` for `ssg`/`ssr` with `local` serving SHALL set `standalone=True` while `WebComPyBuildConfig.standalone` class default SHALL stay `False`. All nine `style x boilerplate` combinations SHALL load and SSR render. `--worker`, `--pwa`, and `--pyproject` SHALL wire valid configs and files.

#### Scenario: [Contract] Local Pyodide default applies only to generated config

- **WHEN** a developer scaffolds with `--mode ssg --pyodide-serving local --yes` or `--mode ssr --pyodide-serving local --yes`
- **THEN** generated `webcompy_config.py` SHALL resolve `standalone=True` while `WebComPyBuildConfig` instantiated without `standalone` SHALL still default to `False`
- **AND** `--pyodide-serving cdn` or `--mode single-file` SHALL generate `standalone=False`

#### Scenario: [Contract] Optional worker, PWA, and pyproject wiring validate cleanly

- **WHEN** a developer scaffolds with `--worker --pwa --pyproject --yes` in a directory without `pyproject.toml`
- **THEN** `app/workers/compute.py` SHALL define a `Procedure` and `WebWorker("compute", entrypoint="app.workers.compute:worker")` bound via `@worker.bind` with zero top-level `run_worker()` calls, and `app/app.py` SHALL register it via `app.workers.register(worker)`
- **AND** generated `PWAConfig` SHALL pass validation and `pyproject.toml` SHALL declare `webcompy-cli` plus an empty `browser` optional dependency group
