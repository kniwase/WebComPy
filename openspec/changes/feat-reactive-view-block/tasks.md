# Tasks

## 1. AST Purity Validator, Source Loader, and Runtime Dependency Probes

- [ ] 1.1 Commit 1 (Red): Add `webcompy.reactive_view` public stubs (`reactive_view`, `ReactiveViewSlot`), re-exports on `webcompy` and `webcompy.html`, and red unit/invariant tests for `co_names` fast-path skipping, source line preservation, zero-leak 0-dependency probing, and compile-time purity diagnostics (`REQ-RVIEW-001`, `REQ-RVIEW-009`, `INV-RVIEW-001`..`INV-RVIEW-003`); verify `uv run pyright` passes and `uv run python -m pytest tests/invariants/test_reactive_view_invariants.py tests/unit/test_reactive_view_ast.py --tb=short` fails with `NotImplementedError`. Commit 2 (Green): Implement AST loader/cache, line-preserving diagnostics, purity validator, and 0-dependency-disposing expression/branch probes; verify `uv run pyright`, `uv run ruff check .`, and those pytest suites pass.

## 2. Expression, Conditional, and Scoped Handle Desugaring

- [ ] 2.1 Commit 1 (Red): Add red acceptance tests for `with reactive_view: return ...`, `@reactive_view` standalone helpers, `with reactive_view() as handle:` + `handle.set(...)`, `if`/`elif`/`else` statements, ternary expressions, reactive f-strings/attributes, and non-wrapped static/identity positions (`REQ-RVIEW-001`..`REQ-RVIEW-003`, `REQ-RVIEW-007`, `REQ-RVIEW-008`); verify `uv run pyright` passes and `uv run python -m pytest tests/acceptance/reactive_view/test_conditionals_and_expressions.py --tb=short` fails as expected. Commit 2 (Green): Implement AST transformers for expressions, non-wrapped argument positions (`on_*`, `bind`, `ref`, `key`), `if` statements/ternaries, and `ReactiveViewSlot` handles, and wire `@define_component()` integration; verify `uv run pyright` and those acceptance tests pass.

## 3. List and `ReactiveDict` Comprehension Desugaring with `key=` Promotion

- [ ] 3.1 Commit 1 (Red): Add red acceptance and Hypothesis property tests for unfiltered list comprehensions (keyed and unkeyed), filtered list comprehensions (`if pred`), and `ReactiveDict.items()` 2-tuple comprehensions (`REQ-RVIEW-004`..`REQ-RVIEW-006`); verify `uv run pyright` passes and `uv run python -m pytest tests/acceptance/reactive_view/test_comprehensions.py tests/invariants/test_reactive_view_oracle.py --tb=short` fails as expected. Commit 2 (Green): Implement comprehension AST extraction, root `key=` promotion (for both HTML DSL elements and components), and runtime `RepeatElement` 3-overload dispatch; verify `uv run pyright`, `uv run ruff check .`, and both test suites pass.

## 4. Browser Parity, SSR/Hydration Verification, and Governance Sync

- [ ] 4.1 Add SSR-to-Direct-Pyodide hydration and live browser interaction tests for `with reactive_view:` components under `tests/acceptance/reactive_view/test_hydration_parity.py` and `tests/browser/test_reactive_view_browser.py`, and verify both `uv run python -m pytest tests/ --tb=short` and `scripts/run-browser-tests.sh` pass.
- [ ] 4.2 Update `openspec/SPEC_INDEX.md` (registering `RVIEW` in the Domain ID Prefix Registry, adding `reactive-view`, `reactive-view-testing`, and `reactive-view-invariants`, and updating File -> Spec mappings), `.agents/skills/webcompy-review/SKILL.md`, and `docs_app/llms_preamble.md`, and verify `python3 scripts/audit_specs.py --strict --check-legacy`, `python3 scripts/check_protected_tests.py --trace`, `python3 scripts/check-docstrings.py`, `python3 scripts/check-doc-spec-refs.py`, and `python3 scripts/check_llms_docs.py` all pass.
