# Design: Remove Hybrid Runtime Mode and MicroPython Remote DOM Renderer

## Context

Main (`v0.0.19` / `4650a50`) supports both default main-thread Pyodide execution and `runtime_mode = "micropython-worker"` (Pyodide App Worker + MicroPython main-thread renderer over a Remote DOM protocol). Before building the new TypeScript runtime and migrating off PyScript, all hybrid and Remote DOM code paths must be cleanly removed while keeping the existing PyScript/Pyodide main-thread path green.

## Decisions

### 1. Retire Canonical Capabilities Cleanly
- Set `retire_capabilities: true` in `.openspec.yaml`.
- Retire `openspec/specs/micropython-renderer/spec.md` (all 8 canonical requirements) and `openspec/specs/remote-dom-protocol/spec.md` (all 5 canonical requirements) using exact `## REMOVED Requirements` headers.
- Update `openspec/specs/doc-spec-references/spec.md` in the same change so `AGENTS.md:33` and `.agents/skills/webcompy-browser-development/SKILL.md:42-43` no longer require or reference the retired specs, ensuring `python3 scripts/check-doc-spec-refs.py` passes.

### 2. Configuration & Schema Stability
- Remove `runtime_mode` completely from `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) and `--runtime-mode` from CLI parsers without retaining compatibility shims (passing them fails via standard Python `TypeError` / `argparse` errors). (`AppConfig` does not declare `runtime_mode`.)
- Keep `PREBUILD_SCHEMA_VERSION = 1` unchanged in Change 1 (and Change 2) so prebuild manifest format remains backward-compatible until the single `1 -> 2` cutover in Change 3.
- Do not delete `webcompy_data.zip` packaging or `_wc_executor.py` generation in Change 1; both are still required by the active PyScript runtime until Change 3.

### 3. Renderer, Port, and Test Harness Cleanup
- Remove `_mpy_renderer/`, `ports/_remote/` (retiring `RemoteCustomElementPort` in `custom-element-components`), `app/_worker_context.py`, and hybrid branches in `router/_scroll.py`, `ports/_browser/_file.py`, `elements/types/_element.py`, and `webcompy_cli/_workers.py`.
- Preserve `elements/types/_teleport.py` (`_is_remote_teleport_target` / `_sync_remote_teleport_target`) and `webcompy_testing/_ports.py:1687` (`simulate_remote_storage_event`).
- Update `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` to remove `micropython-worker` / dual-run boot modes while preserving single-mode Pyodide browser testing.
- In `tests/test_docs_demos.py`:
  - Remove hybrid demo tests (lines 962-1116, including the `@pytest.mark.asyncio` decorator on line 962) and hybrid route assertions (lines 1178-1181).
  - Rename `test_docs_app_defaults_to_pyodide_with_hybrid_demo_routes` (lines 1172-1183) to reflect the single-runtime default and remove line 1175 (`assert config.runtime_mode == "pyodide"`).
  - Keep line 1182 (`webcompy_data.zip`), line 1183 (`_wc_executor.py`), and lines 1186-1287 (PR #371 SQLite showcase) intact.

## Risks / Trade-offs

- **Breaking change for `runtime_mode = "micropython-worker"` users**: Removing the field and CLI flag without compatibility shims causes `TypeError` in `webcompy_config.py` or an `argparse` error on `--runtime-mode`.
- **Loading screen unit tests**: Before deleting `tests/test_mpy_renderer_unit.py`, preserve the documented accessibility contract (`_mpy_renderer/_loading.py:394` `[data-wc-substatus]` `aria-hidden` removal) as the baseline for Change 2's TypeScript `LoadingController`.
