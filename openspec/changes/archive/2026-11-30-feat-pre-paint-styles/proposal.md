# Proposal

## Why

On statically generated (SSG) WebComPy sites such as `docs_app`, HTML is produced at build time without any per-request cookie, so the baked document defaults to `Theme.SYSTEM`. Because PyScript/Pyodide loads asynchronously via `<script type="module">`, the browser renders the device OS color scheme for 0.5–2+ seconds before `RenderContext` and `AppDocumentRoot` boot, read the `webcompy-theme` cookie, hydrate, and switch to the user's saved theme—producing a prolonged Flash of Incorrect Theme (FOIT). More broadly, WebComPy lacks both a Python-native, zero-JavaScript declarative way to apply persisted style variants (`cookie`, `local_storage`, `session_storage`) before First Paint and a low-level pre-paint `<head>` script slot placed ahead of external `<link rel="stylesheet">` tags.

## What Changes

Introduce a three-layer pre-paint style architecture where a Python-declarative API is the primary interface, built-in theme persistence consumes it automatically, and a low-level pre-paint script slot remains available for advanced JavaScript use cases:

- **Declarative Pre-Paint Style API (`app-styles` — Primary Python API, zero user JavaScript)**:
  - Add frozen `PrePaintStyle` dataclass and `pre_paint_vars()` helper in `webcompy.app.styles` (re-exported from `webcompy.app`), accepted directly by `WebComPyApp.append_style(...)`.
  - Emit a single framework-owned, data-driven JSON lookup `<script>` inside `<head>` right after `<style data-webcompy-dynamic="*">` and before any `<link rel="stylesheet">` when one or more `PrePaintStyle` entries are registered. The runner performs exact variant-key lookup into pre-rendered Python CSS strings (preventing raw storage interpolation or CSS injection), handles JSON-encoded strings written by `use_local_storage` / `use_session_storage`, and guards storage reads against restricted contexts (`try/catch`).
  - Add `use_pre_paint_style(spec: PrePaintStyle) -> Signal[str]` composable in `webcompy.app.styles` (re-exported from `webcompy.app`) backed by per-`RenderContext` state and generalized `_post_hydration_callbacks` deferral (`data-webcompy-ssr-variant`), ensuring 0ms First Paint styling alongside zero hydration mismatches on bound controls.
- **Built-in Theme Pre-Paint Integration (`theme-system` — Zero-config consumer)**:
  - Update `ThemeManager.register_style()` to attach pre-paint resolution for the `webcompy-theme` cookie (`light` / `dark`) whenever `WebComPyAppConfig.theme["persist"]` is enabled (the default), and suppress pre-paint script emission when `persist` is `False`.
  - Generalize `_deferred_theme` in `RenderContext` / `AppDocumentRoot` into `_post_hydration_callbacks` (detecting SSR-baked variants via `data-webcompy-ssr-variant` with `_detect_prerendered_theme` fallback), executed immediately after hydration closes and *before* `HeadElement._render()`, eliminating both UI hydration mismatches and any mid-hydration 1-frame theme revert.
- **Low-Level Pre-Paint `<head>` Script Slot (`plugin-script`, `plugin-system`, `head-vdom` — Advanced JS escape hatch)**:
  - Add `pre_paint: bool = False` to `PluginScript` and `append_script(...)` across `WebComPyApp`, `RenderContext`, `AppDocumentRoot`, and `HeadElement`, rendering synchronous pre-paint scripts in `<head>` immediately after dynamic `<style>`s (and after the declarative `PrePaintStyle` runner) and ahead of external `<link rel="stylesheet">` elements.
  - Skip redundant `existing.textContent = resolved` assignments in `HeadElement._render()` when `existing.textContent == resolved`, preserving pre-paint style updates cleanly without style recalculation churn.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `app-styles`: Extend `app.append_style` to accept `PrePaintStyle`; introduce `PrePaintStyle`, `pre_paint_vars()`, data-driven pre-paint JSON runner emission, and the `use_pre_paint_style()` composable with per-`RenderContext` isolation and hydration deferral.
- `theme-system`: Apply persisted `webcompy-theme` cookies synchronously before First Paint on statically generated pages via the declarative pre-paint mechanism (respecting `persist=False`), and align post-hydration callback ordering with `HeadElement._render()` to prevent mid-hydration reverts.
- `head-vdom`: Support `pre_paint: bool = False` on `append_script`, emit pre-paint `<script>` elements in `HeadElement.get_head_content_html()` before `<link>` tags, and skip no-op `textContent` rewrites in `HeadElement._render()`.
- `plugin-script`: Add `pre_paint: bool = False` field to `PluginScript` for synchronous `<head>` pre-paint placement.
- `plugin-system`: Route `pre_paint=True` scripts returned by `WebComPyPlugin.get_scripts()` into the `<head>` pre-paint slot before stylesheets during HTML generation.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are directly resolved by this change (`Browser detection is binary (Emscripten vs other)` remains unchanged, while the framework-generated pre-paint runner handles browser storage reads synchronously before PyScript loads and `RenderContext` keeps SSR/SSG deterministic).

## Non-goals

- Mutating `html[data-theme]` or other `<html>` attributes to represent theme state (preserving the `theme-system` invariant that `<style data-webcompy-dynamic>` is the single source of truth).
- Transpiling arbitrary Python lambdas to JavaScript or using `eval` for pre-paint evaluation (arbitrary pre-paint JS remains an explicit opt-in via `PluginScript(pre_paint=True)` or `append_script(..., pre_paint=True)`).
- Pre-paint DOM text translation for `i18n` catalogs (which continue to rely on SSR/cookie parity per `i18n/spec.md`).
- Replacing `ThemeToggle`'s single-SVG reactive rendering (`toggle.locator("svg").count() == 1` remains intact; page colors render immediately at 0ms while toggle controls update cleanly after hydration).

## Impact

- **Core App & Styles (`packages/webcompy/src/webcompy/app/`)**: `__init__.py`, `_app.py`, `_config.py`, `_render_context.py`, `_root_component.py`, `styles.py`.
- **Head Element & UI Theme (`packages/webcompy/src/webcompy/`)**: `elements/_head.py`, `ui/theme/_manager.py`, `ui/theme/__init__.py`, `plugin/` (`.pyi` stubs if applicable).
- **Server HTML Generation (`packages/webcompy-server/src/webcompy_server/`)**: `_html.py`.
- **Documentation & Spec Governance**: `docs_app/documents/basic_styling.md`, `docs_app/documents/styling_deep_dive.md`, `docs_app/llms_preamble.md`, generated API reference (`scripts/generate_api_reference.py`), `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`.
- **Tests**: Unit tests (`tests/test_theme.py`, `tests/test_hydration_report.py`, `tests/test_head_element.py`, `tests/test_plugin_system.py`, `tests/test_app_styles.py`), browser probes, and E2E tests (`e2e/`).
