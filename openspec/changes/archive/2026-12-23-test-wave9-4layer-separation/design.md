# Design Notes: Wave 9: Physically Separate Tests into 4 Layers (acceptance / invariants / unit / e2e)

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Update `test-execution-paths-invariants` (`INV-TESTPATH-*`) via a delta spec in `specs/test-execution-paths-invariants/spec.md` (removing temporary `skip_specs: true` before authoring) to codify the 4-layer directory layout.
- **Layer-isolated `conftest.py` architecture**: Keep root `tests/conftest.py` strictly limited to `pytest_ignore_collect` (excluding `tests/browser/`) and public-safe reset hooks; relocate private-import fixtures (`_raw`, `_all_component_generators`, `_live_client_cv`, `_TELEPORT_REGISTRY_KEY`, `_active_di_scope`, `FakePyScript`) into `tests/unit/conftest.py`; and provide `tests/acceptance/conftest.py` backed solely by public APIs and `webcompy-testing`.
- **Subdirectory triage & dualrun baseline**: Explicitly triage `tests/files/` (`3` files → `tests/acceptance/` / `tests/unit/`), preserve `tests/conformance/` (`3` test files, governed by `test-execution-paths-invariants`), clean up untracked stale scratch directories (`tests/e2e/`, `tests/e2e_docs/`), and regenerate `tests/.dualrun/eligible.txt` and `tests/.dualrun/ineligible.json` for `packages/webcompy-cli/src/webcompy_cli/_browser_probes.py` after relocating the 304 flat files.
- **Type-check & runtime alignment**: Narrow `pyproject.toml` `[tool.pyright]` `exclude` so `tests/acceptance/` and `tests/invariants/` are type-checked alongside `packages/`, and classify `runtime/tests/*.test.ts` (8 Vitest files) as protected Boundary C contract tests.
