## MODIFIED Requirements

### Requirement: The init command shall scaffold a new project verification [TEST-CLI-003]

- **Traces**: `REQ-CLI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; directory flag scaffold, config import, bootstrap absence, zero-arg `init_project()`
- **Pass-Criteria**: SHALL hold: `webcompy init my-app --yes` exits `0` creating `__init__.py`, `app/__init__.py`, `app/app.py`, `app/static/`, and `webcompy_config.py` with no `bootstrap.py`; zero-arg `init_project()` creates the `reactive-view` `showcase` layout non-interactively.

#### Scenario: Traced requirement 003 holds

- **WHEN** `webcompy init my-app --yes` and zero-argument `init_project()` run in separate empty temporary directories
- **THEN** exit code, file sets, config imports, and `bootstrap.py` absence SHALL match the stated values exactly

### Requirement: Scaffolded init project standard DSL verification [TEST-CLI-052]

- **Traces**: `REQ-CLI-052`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; AST style boundaries across `elements`/`reactive-view`/`flow`, SSR and reactive updates
- **Pass-Criteria**: SHALL hold: all three `showcase` scaffolds have zero `webcompy.elements.raw` uppercase calls; `elements` has zero `reactive_view`; `flow` uses `@define_flow_component()`/`FlowUI`; all routes render and `reactive-view` updates interactively.

#### Scenario: Traced requirement 052 holds

- **WHEN** `webcompy init --style <style> --boilerplate showcase --yes` runs for `elements`, `reactive-view`, and `flow` and each generated app is inspected by AST and rendered via SSR
- **THEN** every AST boundary and SSR/interaction assertion SHALL hold exactly

## ADDED Requirements

### Requirement: Console script webcompy shall be registered with python -m alias preserved verification [TEST-CLI-053]

- **Traces**: `REQ-CLI-053`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; console script help exit and `prog`, module alias help parity, `inspect --help` `prog`
- **Pass-Criteria**: SHALL hold: `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help` exit `0`; top-level usage starts with `webcompy`, and `inspect` usage starts with `webcompy inspect`.

#### Scenario: Traced requirement 053 holds

- **WHEN** `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help` are executed as subprocesses
- **THEN** exit codes and program names SHALL match the stated values exactly

### Requirement: The init command shall support orthogonal flags, single-file exclusions, and separated --yes/--force verification [TEST-CLI-054]

- **Traces**: `REQ-CLI-054`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; flag matrix, `single-file` exclusions, `--yes`/`--force` separation, `pyproject.toml` guard
- **Pass-Criteria**: SHALL hold: incompatible `single-file` flags exit `1` writing zero files; `--yes` on existing files without `--force` exits `1`; `--yes --force` without `--pyproject` preserves existing `pyproject.toml` bytes.

#### Scenario: Traced requirement 054 holds

- **WHEN** incompatible `single-file` invocations, existing-file `--yes` invocations, and existing-`pyproject.toml` `--yes --force` invocations run in temporary directories
- **THEN** exit codes, stderr messages, and file contents SHALL match the stated values exactly

### Requirement: The init command shall provide a hybrid interactive wizard with 2-layer option descriptions verification [TEST-CLI-055]

- **Traces**: `REQ-CLI-055`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; style order and neutral labels, skip/filter, 2-layer ANSI, numbered fallback, non-TTY, exit `130`
- **Pass-Criteria**: SHALL hold: styles order `Elements`/`Reactive View`/`Flow UI` with no recommended label (`Local` recommended); skips/filters match flags; ANSI shows hint+detail; non-ANSI parses numbers; non-TTY exits `1`; `Ctrl+C` restores TTY and exits `130`.

#### Scenario: Traced requirement 055 holds

- **WHEN** the hybrid wizard and prompt helpers run with injected backends, non-ANSI settings, non-TTY stdin, and simulated `KeyboardInterrupt`
- **THEN** option ordering, labels, skips, filters, fallback parsing, exit codes, terminal restoration calls, and completion output SHALL match the stated values exactly

### Requirement: Three-layer scaffold composition shall generate valid 3x3 projects with local Pyodide defaults verification [TEST-CLI-056]

- **Traces**: `REQ-CLI-056`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; 3x3 config/SSR, `standalone=True` vs class `False`, `--worker`/`--pwa`/`--pyproject`
- **Pass-Criteria**: SHALL hold: all nine scaffolds load and SSR render; `ssg`/`ssr` local sets `standalone=True` while class default stays `False`; `--worker`/`--pwa`/`--pyproject` pass worker AST, `PWAConfig.validate()`, and `pyproject.toml` checks.

#### Scenario: Traced requirement 056 holds

- **WHEN** all nine `style x boilerplate` combinations, `cdn`/`single-file` mode variants, and `--worker --pwa --pyproject` are generated and verified in isolated temporary directories
- **THEN** every config value, AST check, validation call, `pyproject.toml` key, and SSR HTML output SHALL match the stated values exactly
