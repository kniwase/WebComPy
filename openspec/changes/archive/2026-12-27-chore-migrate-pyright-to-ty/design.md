# Design: Migrate Static Type Checker from pyright to ty

## Context

See `proposal.md` - Why for motivation. This document records the dry-run baseline measured with `ty 1.5.0`, the technical decisions and trade-offs for replacing `pyright` across all ~1,135 Python files in a single cutover, and the migration mechanics.

### Measured Baseline (`ty 1.5.0` dry-run)

| Metric | `uv run pyright` (partial repo) | `uvx ty check` (same subset) | `uvx ty check` (all 1,135 `.py` files) |
| --- | --- | --- | --- |
| Elapsed time | 37.44s | 1.48s (~25x faster) | 2.09s |
| Diagnostics | 0 errors, 34 warnings | 293 errors, 29 warnings (322 total) | 2,510 errors, 36 warnings (2,546 total) |

Distribution of the 2,546 raw diagnostics across all 1,135 Python files (excluding `docs/`, `.venv/`, `node_modules/`, and `template_data/` during the raw probe):

- Non-unit areas (854 files, 535 raw diagnostics):
  - `packages/webcompy`: 171
  - `e2e/core`: 140 (including 86 in `e2e/core/my_app/router.py`)
  - `tests/acceptance`: 109
  - `docs_app`: 56 (including 15 `DynamicElement` ABC errors and 9 optional `matplotlib`/`numpy`/demo imports)
  - `packages/webcompy-testing`: 19
  - `tests/browser`: 13
  - `packages/webcompy-server`: 9
  - `tests/invariants`: 7
  - `packages/webcompy-cli`: 6
  - `templates/`: 3 (optional `sqlalchemy`/`snowflake.connector` imports)
  - `scripts/`: 2 (`scripts/verify_built_distributions.py`)
- Unit test layer (281 files, 2,011 raw diagnostics): dominated by `DynamicElement` ABC (`366`), `Fake`/`SimpleNamespace` doubles (`279`), `missing-attribute` (`279`), unnarrowed `None` checks (`208`), `Element`/`ElementAbstract` (`202`), `VirtualDOMEvent` (`101`), and mypy-code `# type: ignore[...]` comments (`329`).

Key high-leverage structural clusters across the full repository:

- `abstract-class-instantiation` on `DynamicElement` subclasses (`457` diagnostics)
- `VirtualDOMEvent` vs `DOMEvent` mismatch (`172+` diagnostics across `tests/acceptance/api/test_tier2_interactive.py`, `tests/unit/`, and `webcompy_testing`)
- UI component `TypedDict` optional/`None` mismatches (`~76` diagnostics)
- `e2e/core/my_app/router.py` `RouterPage` component typing (`86` diagnostics)
- `ContextVar[DIScope].set(None)` (`8` diagnostics)
- `tests/acceptance/contracts/test_rpc_contracts_typing.py` (`6` `CoroutineType` vs `Coroutine` mismatches)
- Existing mypy-style `# type: ignore[code]` comments (213 in `packages/`, 329 in `tests/unit/`) and `# pyright: ignore[...]` comments (2 in `packages/webcompy/src/webcompy/rpc/_contracts.py`, 15 across 7 protected test files).

## Goals / Non-Goals

**Goals:**

- Achieve 0 errors and 0 warnings under `uv run ty check` across all repository Python code without a baseline suppression file.
- Preserve existing static typing guarantees for HTML DSL stubs, `elements.raw` re-exports, `ComponentGenerator` overloads, router decorators, `SignalBase` invariants, and RPC contract overloads.
- Eliminate the `# pyright: ignore` bypass in protected test governance and replace subprocess `pyright` calls in tests with `ty check`.

**Non-Goals:**

- Redesigning `create_typed_route()`'s runtime class return contract (see `proposal.md` - Non-goals).
- Enabling opt-in strict `ty` modes (`strict-generic-narrowing`, `strict-equality-semantics`, `return-type-inference = "always"`) beyond `ty` defaults.
- Modifying TypeScript runtime type checking under `runtime/`.

## Decisions

### D1: Direct Cutover Without `ty-baseline.json`

- **Choice**: Replace `pyright` with `ty` and fix all diagnostics across all 1,135 Python files (including `tests/unit/`) in a single change without introducing `ty-baseline.json`.
- **Rationale**: Over half of non-unit diagnostics collapse under 3-4 structural fixes, leaving ~195 non-unit items plus structured `tests/unit/` batches. Avoiding `ty-baseline.json` prevents committing a preview-format JSON backlog file that could churn across `ty` upgrades or mask regressions.
- **Alternatives considered**:
  - *Parallel CI (`pyright` + `ty`)*: Doubles workflow maintenance and delays unifying developer docs and specs.
  - *Baseline file (`ty-baseline.json`)*: Leaves technical debt unaddressed and depends on a preview schema.
  - *Two-change split (`tests/unit/` deferred)*: Chosen against because the project wants complete repository-wide coverage immediately in one cutover.

### D2: `[tool.ty]` Configuration in `pyproject.toml`

- **`[tool.ty.environment]`**:
  - `python-version = "3.12"`
  - `root = [".", "packages/webcompy/src", "packages/webcompy-server/src", "packages/webcompy-cli/src", "packages/webcompy-testing/src", "e2e/core", "docs_app"]`
  - Drop `stubPath`: all 4 `.pyi` files (`ports/_browser/_raw.pyi`, `elements/_tags.pyi`, `elements/raw/__init__.pyi`, `plugin/__init__.pyi`) are colocated PEP 561 stubs discovered automatically.
  - Evaluate `packages/webcompy-cli/src/webcompy_cli/template_data/` resolution (via `extra-paths` or a dedicated `root` entry) while verifying no module-name collision occurs with other `app` packages (such as `e2e/core` or `docs_app`). If a single shared `root` collides on `app`, scope template checking cleanly via a separate `ty` invocation or override during implementation.
- **`[tool.ty.src]`**:
  - `exclude = ["docs/**", "**/node_modules/**", ".venv/**"]` so all repository Python files are checked by default (fixing the prior `include`/`exclude` shadowing bug on `docs_app/`).
- **`[tool.ty.analysis]`**:
  - Replace global `reportMissingImports = "none"` with targeted `allowed-unresolved-imports` for Pyodide-only modules (`"js"`, `"pyodide"`, `"pyodide.**"`) and optional dependencies (`"babel"`, `"babel.**"`, `"pygments"`, `"pygments.**"`, `"matplotlib"`, `"matplotlib.**"`, `"numpy"`, `"numpy.**"`, `"sqlalchemy"`, `"sqlalchemy.**"`, `"snowflake"`, `"snowflake.**"`).
  - Audit the single `polyscript` import in `packages/webcompy/src/webcompy/worker/_runtime.py:685`: remove it if obsolete after the Direct Pyodide cutover, or add it explicitly only if still required by an active fallback.
- **`[tool.ty.rules]` / `[tool.ty.terminal]`**:
  - Keep `ty` defaults including `invalid-type-form = "error"` and `terminal.error-on-warning = true` so CI enforces 0 errors and 0 warnings.

### D3: Core Structural Typing Fixes

- **`DynamicElement` abstract methods** (`packages/webcompy/src/webcompy/elements/types/_dynamic.py` / `_abstract.py`): Resolve the missing concrete `_init_node`/`_create_node` definitions on `DynamicElement` (while preserving runtime behavior and subclass overrides) to eliminate ~457 `abstract-class-instantiation` errors across packages, docs, E2E, and tests in one place.
- **`VirtualDOMEvent` vs `DOMEvent`** (`packages/webcompy-testing/src/webcompy_testing/_dom.py` / `_ports.py`): Align `VirtualDOMEvent` with the `DOMEvent` protocol/interface and `VirtualDOMNode.dispatchEvent` signature to eliminate ~172 errors across `tests/acceptance/api/test_tier2_interactive.py` (minimizing protected-test churn), `tests/unit/`, and `webcompy_testing`.
- **Router decorator signature (`RoutedComponentDef`)** (`packages/webcompy/src/webcompy/router/_sub_router.py`): In the dry-run, `ty`'s set-theoretic generics solver allowed `ComponentContext[None]` (solving `RouterContextT = Never`) and `ComponentContext[int]` (solving `int & TypedRouterContext[...]`) because `RouterContextT` appeared only in contravariant position on the raw-function overload. Changing the raw-function overload parameter to concrete `ComponentContext[TypedRouterContext[Any, Any, Any]]` was verified in the dry-run to accept `RouterContext` and narrowed `TypedRouterContext[...]` while rejecting `ComponentContext[None]`, `ComponentContext[int]`, and zero-arg callables.
- **`invalid-type-form` handling**:
  - Rewrite runtime `__annotations__` assignment in `packages/webcompy-server/src/webcompy_server/data/connection.py` (lines 816, 1020) to construct the runtime `GenericAlias` without triggering `invalid-type-form`.
  - Keep `invalid-type-form = "error"` globally; in `tests/unit/test_router_decorator.py`'s dynamic `create_typed_route()` fixture, pass `--ignore invalid-type-form` (mirroring its existing `pyrightconfig.json` `"reportInvalidTypeForm": "warning"`).
- **UI `TypedDict`s and `ContextVar[DIScope | None]`**: Align optional/`None` field annotations in UI component `TypedDict` definitions and change `ContextVar[DIScope]` declarations set to `None` to `ContextVar[DIScope | None]`.

### D4: Suppression Comment Migration and Protected-Test Governance

- `ty` ignores non-`ty:` codes inside `# type: ignore[code]`. Prefer fixing the underlying types first; where a genuine suppression is unavoidable in non-protected code, use specific `# ty: ignore[<rule>]` (never blanket ignores).
- Extend `scripts/check_protected_tests.py` to reject `# ty: ignore` and `# pyright: ignore` in addition to `# type: ignore` inside `tests/acceptance/` and `tests/invariants/`.
- In `tests/acceptance/contracts/test_rpc_contracts_typing.py`, fix the 6 `assert_type` assertions (`CoroutineType[Any, Any, ...]` or equivalent coroutine-unwrapping type checks) so all 6 `# pyright: ignore[reportAssertTypeFailure, reportUnusedCoroutine]` comments are removed completely.
- For the remaining ~9 `# pyright: ignore[...]` lines in protected tests that intentionally feed invalid runtime values to verify error handling, use `cast(Any, ...)` or `Any`-typed helpers so runtime behavior and assertions remain unchanged with zero suppression comments.
- Coordinate `--guard` approval (`approved-protected-test-edit` PR label) during implementation for any protected test file whose owning capability spec is not co-modified (for example `test_readonly_signal.py`, `test_transfer_meta.py`, `test_server_fetch_port.py`, `test_docs_manifest.py`, `test_browser_tier_gating.py`).

### D5: Subprocess Type-Check Test Adapter

- Migrate `tests/acceptance/html_dsl/test_type_stubs.py`, `tests/acceptance/html_dsl/test_component_invocation.py`, `tests/unit/test_router_decorator.py`, and `tests/unit/test_prebuild_cli.py` from `pyright --outputjson` to `ty check`.
- Use `--output-format gitlab` (JSON array containing `severity` and `location.lines.begin`) or `--output-format concise` for line-level assertions, resolving the `ty` executable reliably inside the active `.venv` (confirm whether `python -m ty` is supported or whether `shutil.which("ty")` / `Path(sys.executable).parent / "ty"` / `uv run ty check` should be used).

## Risks / Trade-offs

- **Large diff volume in `tests/unit/` (~281 files, ~1,490 diagnostics after structural fixes)** → Fix structural root causes first, verify tests after each batch, and partition `tests/unit/` into bounded domain batches (<= 2h tasks).
- **Module-name collisions across root paths (`e2e/core`, `docs_app`, `template_data`)** → Verify `ty check` resolves sibling app modules deterministically; use overrides or a targeted check invocation only if two directories share a top-level package name such as `app`.
- **Protected-test edit guard (`--guard`) blocking implementation PR** → Eliminate errors via framework/testing-helper fixes first (for example `VirtualDOMEvent`), keep remaining protected-test edits strictly type-only with zero assertion weakening, and apply the `approved-protected-test-edit` PR label where required.
- **`ty` release velocity / rule changes** → Pin `ty>=1.5.0` in `pyproject.toml` and matching rev in `.pre-commit-config.yaml`.

## Migration Plan

1. Cut over `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`, and expand `scripts/check_protected_tests.py` (TDD).
2. Fix core structural typing defects (`DynamicElement`, `VirtualDOMEvent`, `ContextVar`, `connection.py`, `_sub_router.py`) and clear all 4 workspace packages.
3. Migrate subprocess typing tests and clear protected, conformance, and browser test layers.
4. Clear `docs_app/`, `e2e/`, `scripts/`, `templates/`, and `template_data/`.
5. Clear `tests/unit/` in three bounded batches until `uv run ty check` reports 0 errors and 0 warnings repository-wide.
6. Switch `.github/workflows/ci.yml`, `openspec/config.yaml`, `openspec/specs/rpc-contracts/spec.md` `## Purpose`, docs, and skills to `ty`, then run full local CI verification.
7. **Rollback**: Because this migration makes no runtime contract changes and uses no baseline format migration, reverting the pull request restores `pyright` cleanly.
