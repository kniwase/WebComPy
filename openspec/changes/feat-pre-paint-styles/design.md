# Design

## Context

See `proposal.md` for motivation. Currently:

- In SSG (`webcompy generate`), HTML is rendered without a request `Cookie` header, so `ThemeManager` initializes with `Theme.SYSTEM` (or `WebComPyAppConfig.theme["default"]`) and bakes `@media (prefers-color-scheme: dark)` CSS into `<style data-webcompy-dynamic="0">` while baking `ThemeToggle` controls with `"System"` attributes/SVG.
- In the browser, `core.js` loads via `<script type="module">` (deferred), downloads Pyodide/wheels, and runs `app.run()`. During `RenderContext.__init__()`, `_detect_prerendered_theme()` inspects `<style data-webcompy-dynamic="0">`.textContent` to infer what theme the server baked into `<body>`, stashes any differing cookie theme in `ctx._deferred_theme`, and applies it inside `AppDocumentRoot._render()` after hydration closes.
- Meanwhile, `PluginScript` only supports `in_head=True|False` (emitting at the end of `<head>` after all stylesheets, or at the end of `<body>`), and `app.append_style` only accepts `str | Computed[str]`, giving Python developers no zero-JavaScript mechanism to apply `cookie` / `localStorage` / `sessionStorage` styles before First Paint.

Updating `style[data-webcompy-dynamic="0"]` naively from an external script would also hit two traps:
1. `_detect_prerendered_theme()` parses `textContent` and would misread the SSR-baked theme, causing UI hydration mismatches on `ThemeToggle`.
2. `AppDocumentRoot._render()` currently calls `await self._head_element._render()` *before* `await scheduler.await_pending(only_render=True)` and *before* applying deferred updates, which temporarily overwrites `<style data-webcompy-dynamic="0">` back to `Theme.SYSTEM` mid-hydration.

## Goals / Non-Goals

**Goals:**
- Achieve zero-flash (0ms First Paint) theme and custom persisted-style rendering on statically generated pages without requiring application developers to write JavaScript.
- Keep `ThemeManager` zero-config by running built-in theme persistence on top of the declarative `PrePaintStyle` mechanism.
- Expose a low-level `pre_paint=True` script placement slot (`PluginScript` and `append_script`) ahead of all `<link>` stylesheets for advanced JavaScript use cases.
- Guarantee zero hydration mismatches and zero mid-hydration style reverts, while maintaining full per-`RenderContext` isolation across concurrent SSR requests.

**Non-Goals:**
- Adding `data-theme` attributes to `<html>` (violates `theme-system/spec.md`).
- Executing arbitrary user Python expressions via `eval` or a Python-to-JS compiler at pre-paint time.
- Pre-paint localization/translation of DOM text nodes (`i18n` remains SSR/cookie-driven).

## Decisions

### 1. Three-Layer Pre-Paint Architecture
```text
+-------------------------------------------------------------------------+
| Layer 3 (Built-in): ThemeManager                                        |
|   * Calls app.append_style(self._css) and attaches cookie pre-paint     |
|     spec ("webcompy-theme", case_insensitive=True) when persist=True    |
+-------------------------------------------------------------------------+
                                   |
                                   | shares lookup engine & deferral
                                   v
+-------------------------------------------------------------------------+
| Layer 2 (Main Python API): PrePaintStyle / pre_paint_vars /             |
|                            use_pre_paint_style                          |
|   * Immutable spec (storage, key, default, variants, case_insensitive)   |
|   * Accepted by app.append_style(...)                                   |
|   * Emits ONE shared JSON table runner in <head>                        |
|   * Per-context Signal[str] + post-hydration sync on SSR/static diff    |
+-------------------------------------------------------------------------+
                                   |
                                   | emits into pre-paint <head> slot
                                   v
+-------------------------------------------------------------------------+
| Layer 1 (Low-level JS escape hatch): pre_paint=True <head> slot         |
|   * PluginScript(..., pre_paint=True)                                   |
|   * app/ctx/root/HeadElement.append_script(..., pre_paint=True)         |
|   * Synchronous placement in <head> before <link rel="stylesheet">      |
|   * HeadElement._render() / subscriber skip no-op textContent writes    |
+-------------------------------------------------------------------------+
```

- **Rationale**: Making Layer 2 (`PrePaintStyle`) the primary Python API aligns with WebComPy's zero-JS promise (`overview/spec.md`), keeping `ThemeManager` free of duplicated JS generation while exposing Layer 1 (`pre_paint=True`) cleanly for custom plugin/JS scenarios.
- **Alternatives considered**: Building only a theme-specific inline script (leaves custom user preferences like density/palette unsolved), or building only `PluginScript(pre_paint=True)` (forces every developer to hand-write storage-parsing and hydration-safe JS).

### 2. Exact `<head>` Ordering & `_html.py` Integration
In `HeadElement.get_head_content_html(extra_pre_paint_html: str = "")` and `webcompy_server/_html.py`:

```text
<head>
  1. <title>, <meta> (from HeadPropsStore; e.g., charset, viewport)
  2. <style id="webcompy-scoped-styles">*[hidden]{display: none;}</style>
  3. <style data-webcompy-dynamic="{idx}" [data-webcompy-ssr-variant="{v}"]>
  4. [Layer 2] Single shared PrePaintStyle JSON lookup <script> (if any)
  5. [Layer 1] HeadElement pre_paint=True scripts, then PluginScript(pre_paint=True)
  6. <link> elements from HeadElement (app.set_head / append_link)
  7. <base>, meta[color-scheme], <link index.css>, scoped <style data-webcompy-cid>,
     <link core.css>, manifest, <script type="module" core.js>, regular head scripts
</head>
```

- **Rationale**: In `_html.py`, `generate_html()` injects `HeadElement.get_head_content_html()` at the very top of `<head>` *before* `<link rel="stylesheet" href=".../_webcompy-ui/index.css">` and *before* app `<link>` elements such as `/styles/components.css` in `docs_app`. Placing steps 4 and 5 right after step 3 and strictly before step 6 ensures synchronous pre-paint scripts mutate `<style data-webcompy-dynamic="*">` immediately during HTML parsing, without waiting for external CSS network fetches and before First Paint.
- **`_html.py` boundary**: `PluginScript(pre_paint=True)` entries from `AppConfig.scripts` and `PluginManager.scripts` continue to be rendered in `_html.py` via `_render_plugin_script(..., asset_hashes=...)` and passed into `get_head_content_html(extra_pre_paint_html=...)`, preserving `head-vdom/spec.md`'s separation of plugin scripts from `HeadElement` state.

### 3. Data-Driven JSON Lookup Runner (Security & Storage Parity)
- **Payload**: A single inline `<script>` (`(()=>{...})();`) emitted only when active pre-paint bindings exist. It embeds a JSON array (`</` escaped as `<\/` and `<!--` escaped as `\u003c!--`) of entries:
  `{"i": style_index, "s": "cookie" | "local_storage" | "session_storage", "k": key, "v": [[variant, css_str], ...], "ci": bool}`.
- **Security**: The runner reads the browser storage value inside `try { ... } catch (_) {}` and resolves the CSS via linear `[variant, css]` pair matching (`mv()`), while `rc(k)` stores cookies in a `Map`. Untrusted cookie/storage strings are never interpolated into CSS, literal `"__proto__"` keys cannot trigger prototype-setter mutations, and prototype properties (`__proto__`, `constructor`, `toString`) cannot match.
- **Storage compatibility**:
  - `cookie`: splits `document.cookie` on `";"`, trims and `decodeURIComponent`s names and values; if `entry.ci` is true (`ThemeManager`), checks exact match then `val.toLowerCase()` to match `read_theme_from_cookie()` in `webcompy/ui/theme/_server.py`.
  - `local_storage` / `session_storage`: parses stored JSON strings (`JSON.parse(raw)`) when valid so `PrePaintStyle` interoperates seamlessly with `use_local_storage` / `use_session_storage` (`json.dumps` format in `webcompy/storage/_composable.py`), falling back to raw string matching if unquoted.
- **Theme integration without breaking existing callers**: `ThemeManager.register_style()` continues calling `self._app.append_style(self._css)` once (preserving existing `FakeApp` unit-test contracts and `theme-system/spec.md`), and when `self._is_persist_enabled()` attaches the theme `PrePaintStyle` descriptor (`storage="cookie"`, `key=THEME_COOKIE_NAME`, `case_insensitive=True`) to that style index on the active `HeadElement` (or via a lightweight helper on `RenderContext`).

### 4. `RenderContext` Isolation, `data-webcompy-ssr-variant`, and Post-Hydration Flush Ordering
- **Immutability & DI isolation**: `PrePaintStyle` is `@dataclass(frozen=True)` with an immutable `MappingProxyType[str, str]` for `variants`. Runtime `Signal[str]` instances created by `use_pre_paint_style(spec)` (or implicitly during `append_style(spec)`) live inside a per-`RenderContext` registry (`_PRE_PAINT_SIGNALS_KEY` in `DIScope`), ensuring full isolation across concurrent SSR requests.
- **SSR variant preservation**: `HeadElement.get_head_content_html()` emits `data-webcompy-ssr-variant="{variant}"` on every `<style data-webcompy-dynamic="{idx}">` bound to a `PrePaintStyle` (including `ThemeManager` when `persist=True`). Browser initialization reads `data-webcompy-ssr-variant` first (falling back to `_detect_prerendered_theme()` for index `0` when absent) so pre-paint mutation of `textContent` never obscures which variant the server baked into `<body>`.
- **Generalized post-hydration callbacks**: Replace `RenderContext._deferred_theme` with `RenderContext._post_hydration_callbacks: list[Callable[[], None]]` (plus `_add_post_hydration_callback()` / `_flush_post_hydration_callbacks()`).
- **Hydration & Head reconciliation sequence**:
  ```text
  AppDocumentRoot._render() [browser]:
    1. Hydrate child VDOM nodes + await scheduler.await_pending(only_render=True)
    2. Close hydration window (_hydration_in_progress = False, _hydration_payload_closed = True)
    3. Flush ctx._flush_post_hydration_callbacks()
       -> Updates ThemeManager / PrePaintStyle signals WITHOUT re-writing storage
       -> Bound UI controls (ThemeToggle, <select>, etc.) sync with zero mismatch
       -> Dynamic style subscriber skips DOM write if el.textContent == new_css
    4. await self._head_element._render()
       -> Injects scoped styles; skips dynamic <style> write if existing.textContent == resolved
    5. Fade out / remove #webcompy-loading
  ```
- **Rationale**: Moving `self._head_element._render()` after `_flush_post_hydration_callbacks()` guarantees two properties: (a) `<style data-webcompy-dynamic="*">` is never briefly overwritten with stale SSR CSS while `await_pending(only_render=True)` yields, and (b) lazy/async components rendered during `await_pending` still have their `<style data-webcompy-cid="...">` stylesheets injected in the single `_head_element._render()` pass.

## Risks / Trade-offs

- **[Inline `<head>` payload growth with large variant maps]** -> Mitigation: Only `PrePaintStyle` entries explicitly registered on the app are serialized; for `ThemeManager`, dark tokens total ~1.1 KB uncompressed (~350 B gzipped) and share a single JSON loop.
- **[Browser storage exceptions in sandboxed iframes or strict privacy modes (`SecurityError` on `localStorage`/`sessionStorage`)]** -> Mitigation: Wrap storage access in `try { ... } catch (_) {}` inside the generated runner and in Python storage helpers so strict environments degrade gracefully to `default` without aborting page parse.
- **[`data-webcompy-ssr-variant` attribute absent on pre-existing static HTML or unit-test DOM fixtures]** -> Mitigation: Keep `_detect_prerendered_theme()` as the fallback for index `0` when `data-webcompy-ssr-variant` is absent.
- **[`AppDocumentRoot._render()` moving `HeadElement._render()` after `_await_pending`]** -> Mitigation: Verify in `tests/test_hydration_report.py` and `tests/test_head_element.py` that scoped styles, title updates, and hydration-closed assertions all pass with the updated ordering.
