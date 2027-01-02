## Context

Stage 1 introduces the `webcompy` console script and replaces the fixed `template_data/` copy workflow with a hybrid interactive `webcompy init [directory]` wizard backed by a 3-layer pure scaffold composer. Stage 2 (a separate follow-up change) will add zero-config single-script `webcompy run` and `webcompy generate <script.py>`.

## Goals / Non-Goals

**Goals:**
- Provide `webcompy` directly on `PATH` via `[project.scripts]` without breaking `python -m webcompy`.
- Give every `init` prompt choice a 1-to-1 CLI flag so CI and AI agents can reproduce any setup non-interactively.
- Offer three neutral authoring styles ordered `elements` -> `reactive-view` -> `flow` (default `elements`, none marked recommended) with clear 2-layer descriptions in the interactive prompt.
- Default generated `webcompy_config.py` for `ssg` and `ssr` to `standalone=True` (local pre-downloaded Pyodide) while keeping the `WebComPyBuildConfig` class default `False`.
- Keep all CLI additions pure Python stdlib with no new runtime dependencies and keep `webcompy_cli.__init__.__all__` unchanged.

**Non-Goals:**
- Single-script execution/generation and PEP 723 parsing (Stage 2).
- Modifying `WebComPyBuildConfig` defaults or existing project-mode CLI workflows.
- Marking any authoring style as recommended.

## Decisions

### 1. Console script placement and `prog` alignment
- **Decision**: Define `[project.scripts]` in `packages/webcompy-cli/pyproject.toml` as `webcompy = "webcompy.__main__:main"`, and set `maincommand = "webcompy"` in `_argparser.py` and `prog="webcompy inspect"` in `_inspect.py`.
- **Rationale**: `webcompy-cli` owns the CLI tooling (and already depends on `webcompy`), so installing `webcompy-cli` or `webcompy[cli]` exposes `webcompy` without pulling CLI entry points into browser-only `webcompy` installs. `python -m webcompy` invokes the exact same `main()` entry point.

### 2. Neutral authoring style naming and ordering
- **Decision**: Use `--style` values `elements`, `reactive-view`, and `flow` in that exact interactive display order, with `elements` as the default for `--yes` and initial focus. None of the three styles carries a `(Recommended)` marker.
- **Rationale**: Aligning CLI values 1:1 with `webcompy.elements`, `webcompy.reactive_view`, and `webcompy.flow` avoids the ambiguity of calling only one branch "dsl" when both `elements` and `reactive-view` use `webcompy.elements`. Ordering from foundational (`elements`) to syntactic sugar (`reactive-view`) to top-down imperative (`flow`) keeps the mental model clear without steering users toward one style over another.

### 3. Pure-stdlib 2-layer interactive prompt (`_init_prompt.py`)
- **Decision**: Add private module `_init_prompt.py` with `PromptOption(value, label, hint, detail)` and a `PromptBackend` protocol supporting `select`, `multiselect`, `text`, and `confirm`. ANSI terminals render inline dim `hint` text beside every option plus a dynamic `detail` pane below the list for the focused item. Non-ANSI terminals (`NO_COLOR`, `TERM=dumb`, or raw-mode errors) fall back to numbered prompts printing `N. <label> — <hint>`.
- **Rationale**: Zero external TUI dependencies, deterministic unit testing via injected `PromptBackend`, and immediate discoverability of what each option generates. POSIX `termios` state is always restored inside `finally` blocks so exceptions or `Ctrl+C` never leave the terminal corrupted.

### 4. Three-layer scaffold composition (`_init_scaffold.py`) and single-source constraints
- **Decision**: Model resolved inputs as `InitOptions` and generate a pure `ScaffoldPlan(root_dir, files, directories, options)` in three layers:
  1. Config & project foundation (`webcompy_config.py`, optional `pyproject.toml`, root `__init__.py`, `app/static/`).
  2. App skeleton & orthogonal features (`app/__init__.py`, `app/app.py`, optional `app/router.py`, optional `app/workers/compute.py` using `Procedure` + `WebWorker("compute", entrypoint="app.workers.compute:worker")` + `@worker.bind(...)` + `app.workers.register(worker)`).
  3. UI components (`3 style x 3 boilerplate` matrix).
- Put `single-file` compatibility checks and defaults in single-source helpers shared by both the interactive wizard (filtering/skipping) and CLI validation (rejecting conflicting flags).
- **Rationale**: Prevents combinatorial template duplication and guarantees interactive menus and CLI validation cannot drift apart.

### 5. Backward compatibility for `init_project()` and `template_data/` consolidation
- **Decision**: Change `init_project()` to `init_project(options: InitOptions | None = None, *, force: bool = False, explicit_pyproject: bool = False, backend: PromptBackend | None = None) -> ScaffoldPlan`. Calling `init_project()` with no arguments executes the backward-compatible preset (`style="reactive-view"`, `boilerplate="showcase"`, `mode="ssg"`, `pyodide_serving="local"`, `router="history"`, `pwa=False`, `worker=False`, `pyproject=False`) non-interactively so existing callers and tests stay intact. Consolidate static `template_data/` files into `_init_scaffold.py` and remove `template_data/` after user confirmation.
- **Rationale**: Single source of truth for all templates with zero breaking change for direct `init_project()` callers.

### 6. `--yes` vs `--force` and non-TTY behavior
- **Decision**: `--yes` accepts default values for omitted wizard options; `--force` permits overwriting existing target files. Existing `pyproject.toml` is skipped unless both `--pyproject` and `--force` are supplied. Non-TTY stdin without `--yes` (when prompts remain) or without `--force` (when target files already exist) raises `WebComPyCliException` and exits `1` rather than hanging or raising `EOFError`.
- **Rationale**: Keeps CI and agent runs deterministic and safe against accidental overwrites.

### 7. Protected test update strategy
- **Decision**:
  - Update `tests/acceptance/cli/test_init_template_dsl.py` (`TEST-CLI-052`) alongside the `cli` delta spec so it passes `--style reactive-view --boilerplate showcase --yes` and additionally asserts `elements` and `flow` templates.
  - Update `tests/invariants/test_docs_cli_reference.py` (`INV-DOCSTR-007`) to accept `webcompy <subcommand>` rows and assert `### init` flags match the parser. Because this invariant test tracks `api-docstrings-invariants`, the PR will carry the `approved-protected-test-edit` label.

## Risks / Trade-offs

- **ANSI rendering differences across terminals**: Mitigated by isolating raw key reading behind `PromptBackend`, detecting `NO_COLOR`/`TERM=dumb`/raw-mode errors, and restoring `termios` inside `finally`.
- **Worker scaffold API drift**: Mitigated by using the documented `Procedure` / `@worker.bind` / `app.workers.register` API and verifying AST compliance plus config loading in unit tests.
- **LLM docs byte budgets**: `Server & Tooling` pages feed `llms-small.txt` (currently ~274.5 KB of 300 KB). Keep CLI doc updates concise and verify with `python3 scripts/check_llms_docs.py`.
- **`ComponentStore` / `sys.modules` pollution across 9 scaffold tests**: Mitigated by isolating `sys.modules` and resetting component state between test cases.
- **No-`template_data/` wheel packaging**: Mitigated by building the `webcompy-cli` wheel into `.tmp/` and inspecting `entry_points.txt`, `_init_prompt.py`, `_init_scaffold.py`, and absence of `template_data/`.

## Migration Plan

- `python -m webcompy <cmd>` continues to work identically alongside `webcompy <cmd>`.
- Automated scripts invoking `python -m webcompy init` in non-TTY environments should pass `--yes` (and `--force` if overwriting existing files) and may pin `--style reactive-view --boilerplate showcase` to match the previous starter output.
- Generated `webcompy_config.py` for `ssg`/`ssr` uses `standalone=True` by default; pass `--pyodide-serving cdn` to opt out.
