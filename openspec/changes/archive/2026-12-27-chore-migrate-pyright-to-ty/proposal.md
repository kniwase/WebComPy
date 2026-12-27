# Proposal: Migrate Static Type Checker from pyright to ty Across All Repository Python Code

## Why

`uv run pyright` currently takes ~37.4s to check only a subset of the repository (`packages/*/src` plus protected tests, silently excluding `docs_app/`, `tests/unit/`, `tests/browser/`, `e2e/`, `scripts/`, and `templates/`) while emitting 34 non-blocking `reportAttributeAccessIssue` warnings and globally suppressing unresolved imports via `reportMissingImports = "none"`. Astral's `ty` (v1.5.0+, stable since 1.0) checks the exact same subset in ~1.5s (~25x faster) and checks all ~1,135 Python files across the entire repository in ~2.1s, unifying Python tooling on Astral (`uv` + `ruff` + `ty`), surfacing latent ABC and type mismatches, and providing targeted `allowed-unresolved-imports` for Pyodide and optional dependencies.

## What Changes

- **Replace `pyright` with `ty` in a single direct cutover (no `ty-baseline.json`)**
  - Replace `pyright>=1.1.408` with `ty>=1.5.0` in root `pyproject.toml` `[dependency-groups] dev` and update `uv.lock`; replace `[tool.pyright]` with `[tool.ty]`.
  - Replace `RobertCraigie/pyright-python` with `astral-sh/ty-pre-commit` in `.pre-commit-config.yaml`.
  - Update `.github/workflows/ci.yml` (`typecheck` job, artifact log name `ci-typecheck-ty.log`, summary comment, and AI review prompt context).
- **Expand static type checking to all repository Python code (~1,135 files) with 0 errors and 0 warnings**
  - Cover `packages/` (all 4 workspace packages), `tests/` (all layers: `acceptance`, `invariants`, `conformance`, `browser`, `unit`, `conftest.py`), `docs_app/`, `e2e/`, `scripts/`, `templates/`, and `packages/webcompy-cli/src/webcompy_cli/template_data/`, excluding only generated output and external environments (`docs/**`, `**/node_modules/**`, `.venv/**`).
  - Keep `invalid-type-form = "error"` globally (fix runtime `GenericAlias` annotations in `packages/webcompy-server/src/webcompy_server/data/connection.py`; handle `create_typed_route()`'s dynamic runtime class individually in `tests/unit/test_router_decorator.py`).
  - Replace blanket `reportMissingImports = "none"` with targeted `[tool.ty.analysis] allowed-unresolved-imports` for Pyodide-only (`js`, `pyodide`, `pyodide.**`) and optional third-party modules (`babel`, `babel.**`, `pygments`, `pygments.**`, `matplotlib`, `matplotlib.**`, `numpy`, `numpy.**`, `sqlalchemy`, `sqlalchemy.**`, `snowflake`, `snowflake.**`), and audit/clean the lone `polyscript` import in `packages/webcompy/src/webcompy/worker/_runtime.py`.
- **Resolve core structural typing defects and migrate suppression comments**
  - Fix high-impact root causes: `DynamicElement` abstract methods (`_init_node`/`_create_node`), `VirtualDOMEvent` vs `DOMEvent` compatibility in `webcompy_testing`, UI component `TypedDict` optional/`None` mismatches, `ContextVar[DIScope | None]` declarations, and `_sub_router.py` `RoutedComponentDef` using concrete `ComponentContext[TypedRouterContext[Any, Any, Any]]` so `ty`'s set-theoretic solver rejects `ComponentContext[None]`, `ComponentContext[int]`, and zero-argument route handlers.
  - Resolve or convert existing mypy-style `# type: ignore[...]` comments (which `ty` ignores unless prefixed with `ty:`) and `# pyright: ignore[...]` comments across packages, docs, E2E fixtures, scripts, templates, and tests.
- **Migrate subprocess type-check tests and harden protected-test governance**
  - Update the 4 subprocess type-check test files (`tests/acceptance/html_dsl/test_type_stubs.py`, `tests/acceptance/html_dsl/test_component_invocation.py`, `tests/unit/test_router_decorator.py`, `tests/unit/test_prebuild_cli.py`) from `pyright --outputjson` to `ty check` (`--output-format gitlab` / `concise`).
  - Extend `scripts/check_protected_tests.py` to forbid `# ty: ignore` and `# pyright: ignore` alongside `# type: ignore` in protected Python test layers (`tests/acceptance/`, `tests/invariants/`), and remove all 15 existing `# pyright: ignore[...]` comments from protected tests (including fixing `tests/acceptance/contracts/test_rpc_contracts_typing.py` so `assert_type` passes without suppression comments).
- **Update OpenSpec specs, config, docs, and skills**
  - Update behavior specs (`components`, `html-dsl`, `router`, plus `rpc-contracts` `## Purpose` during apply/sync) to tool-agnostic static type checking wording, and update verification and invariant specs (`components-testing`, `html-dsl-testing`, `router-testing`, `rpc-contracts-testing`, `reactive-invariants`, `test-execution-paths-invariants`) to specify `ty`.
  - Update `openspec/config.yaml`, `AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `.agents/skills/webcompy-local-ci/SKILL.md`, and `docs_app/documents/{rpc_contracts,basic_reactive_view}.md`.

## Behavior Boundaries Affected

- `end-user`: None (zero runtime behavior change to rendered DOM, routing, hydration, or user-facing UI; documentation prose in `docs_app/` updates tool mentions).
- `api`: Static typing contracts for `webcompy.elements`, `webcompy.elements.raw`, `ComponentGenerator` overloads, router decorators (`@router.page`, `@sub.layout`, `@router.not_found`), and RPC `batch`/`notify` overloads remain enforced under `ty` (fixing `_sub_router.py` so `ComponentContext[None]`, `ComponentContext[int]`, and zero-argument functions remain rejected under set-theoretic typing).
- `contract`: Repository-wide static type checking switches from `pyright` to `uv run ty check` across all Python code (0 errors, 0 warnings), the protected-test anti-tamper gate (`scripts/check_protected_tests.py`) expands to forbid `# ty: ignore` and `# pyright: ignore`, and CI/pre-commit/local-CI workflows enforce `ty`.

## Known Issues Addressed

- Eliminates the 34 unaddressed `reportAttributeAccessIssue` warnings silently passing under `pyright`.
- Eliminates the protected-test anti-tamper loophole where 15 `# pyright: ignore[...]` directives bypassed the `# type: ignore` ban.
- Eliminates the `pyproject.toml` `include`/`exclude` shadowing bug that silently excluded `docs_app/` from type checking.
- Fixes latent `DynamicElement` ABC instantiation and `VirtualDOMEvent`/`DOMEvent` signature mismatches uncovered by `ty`.

## Non-goals

- Introducing `ty-baseline.json` or maintaining parallel `pyright` and `ty` CI jobs.
- Changing runtime behavior of WebComPy components, signals, elements, router, RPC, server, or CLI (all typing fixes must preserve existing runtime contracts).
- Enabling `ty`'s experimental or opt-in strict flags (`strict-generic-narrowing`, `strict-equality-semantics`, `return-type-inference = "always"`) beyond `ty`'s default rules during this migration.
- Redesigning `create_typed_route()`'s runtime class API (the dynamic runtime class variable remains supported with fixture-level `invalid-type-form` handling in the router decorator typing test).
- Modifying TypeScript runtime type checking (`tsc` under `runtime/`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `components`: Update `REQ-COMP-037` scenario wording to reference a static type checker instead of `pyright`.
- `components-testing`: Update `TEST-COMP-037` verification criteria to specify `ty`.
- `html-dsl`: Update `REQ-HTMLDSL-010` scenario wording to reference a static type checker instead of `pyright`.
- `html-dsl-testing`: Update `TEST-HTMLDSL-010` verification criteria to specify `ty`.
- `router`: Update `REQ-ROUTER-031` scenario wording to reference a static type checker instead of `pyright`.
- `router-testing`: Update `TEST-ROUTER-031` verification criteria to specify `ty` (ignoring `invalid-type-form` only on the dynamic `create_typed_route()` fixture).
- `rpc-contracts-testing`: Update `TEST-RPCCON-008` to include `ty` `assert_type` verification on `batch` overloads with zero suppression comments.
- `reactive-invariants`: Update `INV-REACT-001` scenario to verify `uv run ty check` reports no `missing-attribute` error.
- `test-execution-paths-invariants`: Update `INV-TESTPATH-011` to forbid `# ty: ignore` and `# pyright: ignore` in protected Python tests and require all repository Python code to pass `uv run ty check` with zero errors and zero warnings.

> Note: `openspec/specs/rpc-contracts/spec.md` `## Purpose` (line 5) has no requirement-level delta; its `pyright` mention will also be updated to tool-agnostic static type checking wording during apply/sync.

## Impact

- **Tooling & CI**: `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `scripts/check_protected_tests.py`.
- **Codebase & tests**: `packages/{webcompy,webcompy-server,webcompy-cli,webcompy-testing}/`, `tests/{acceptance,invariants,conformance,browser,unit,conftest.py}`, `docs_app/`, `e2e/`, `scripts/`, `templates/`.
- **Docs & OpenSpec**: `openspec/config.yaml`, `openspec/specs/` (9 delta specs plus `rpc-contracts` `## Purpose`), `AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `.agents/skills/webcompy-local-ci/SKILL.md`, `docs_app/documents/{rpc_contracts,basic_reactive_view}.md`.
