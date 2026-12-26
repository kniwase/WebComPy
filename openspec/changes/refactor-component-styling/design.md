# Design: Unified `webcompy.css` Component/Global Styling and `cls` Hook Unification

## Context & Alternatives Evaluated

1. **Class-based atomic/stylesheet DSL (`webcompy.css`) + unified `cls: ClassValue` surface (selected)**: Deterministic content-hashed `CssClass` tokens (`.wc-<hash8>`) declared via `css()` or `StyleSheet`, paired with `GlobalStyleSheet` for app-wide rules, inline reactive CSS custom properties (`style={"--accent": sig}`) for dynamic values, and a single `cls` / `cls_<part>: ClassValue` contract shared across `webcompy.elements`, `@define_component(cls=...)`, `RouterLink(cls=...)`, `CodeBlock(cls=...)`, and `webcompy.ui`.
2. **Retain `webcompy-cid-*` attribute scoping or dual `cls` / `class_name` naming (rejected)**: Attribute scoping requires runtime selector rewriting and per-node attribute stamping, while keeping `class_name: str` on `webcompy.ui` components alongside `div(cls=...)` in `webcompy.elements` fragments user authoring and prevents passing rich `ClassValue` (`CssClass`, reactive dicts/lists, `Signal`) directly to UI components.
3. **Compile-time external CSS bundler (rejected)**: Breaks WebComPy's pure-Python runtime model in Pyodide and adds a mandatory JS build toolchain.

### Architecture Highlights

- **Deterministic Hashing & `CssClass`**: Rules are canonicalized (sorted keys, normalized nested blocks) and hashed with SHA-256 truncated to 8 hex chars (`.wc-<hash8>`), returning an immutable `CssClass` (`str` subclass carrying its compiled rule metadata) so SSR and CSR emit identical class names without hydration mismatches.
- **Recursive `ClassValue` & Per-`RenderContext` Critical CSS**: `webcompy.elements` exports `ClassValue` publicly in `__all__` (typed recursively in `_dsl.py` and `_tags.pyi` without introducing `elements/__init__.pyi`) and supports recursive sequences (`[framework_cls, themed_cls, user_cls]`) where any element can itself be a `str`, `CssClass`, `SignalBase[str]`, nested sequence, or `dict[str, bool | SignalBase[bool]]`. Resolving a `ClassValue` during render records every referenced `CssClass` rule ID in the active `RenderContext` (never a process-global mutable registry). SSR serializes only collected rules into `<style data-webcompy-css>`; CSR adopts hydrated rule IDs and injects newly encountered rules idempotently.
- **Unified `cls` / `cls_<part>` Styling Hooks (Clean Break)**:
  - `@define_component(cls=...)` (and `Router`/`SubRouter` `page`, `add_page`, `layout`, `not_found`) accepts static `ClassValue` and rejects reactive `SignalBase` with `TypeError` at definition time so module-level component definitions cannot share mutable signal state across instances.
  - `RouterLink` accepts `cls: ClassValue = None` (preserved across `[...]` subscripting with zero edges on discarded intermediates, composed ahead of `active_class`, and raising `TypeError` on collision with `attrs={"class": ...}`).
  - `CodeBlock` accepts `cls: ClassValue` (root `<pre>` or container `<div>`) plus `cls_pre` and `cls_copy` when `copyable=True`.
  - All `webcompy.ui` headless and themed components replace `class_name` and `class_<part>` with `cls: ClassValue` and `cls_<part>: ClassValue` (`cls_panel`, `cls_backdrop`, `cls_trigger`, `cls_content`, `cls_menu`, `cls_header`, `cls_body`, `cls_footer`, `cls_input`, `cls_label`, `cls_legend`, `cls_control`, `cls_error`, `cls_fill`, `cls_tablist`, `cls_tab`, `cls_item`, `cls_dismiss`, `cls_dropzone`, `cls_prompt`, `cls_hint`, `cls_file_list`, `cls_clear_button`, `cls_button`), composing `[framework_cls, themed_cls, user_cls]` so user classes always follow defaults, and raising `TypeError` at runtime (in addition to `pyright` `TypedDict` checks) if legacy `class_name` or `class_*` keys are supplied.
- **Reactive Values**: Dynamic per-instance CSS property values use reactive inline CSS custom properties (`style={"--progress": progress_signal}`) referenced by static `StyleSheet` rules (`width: var(--progress)`), eliminating runtime `<style>` re-parsing on every signal tick.
- **Cascade Layer Order**: `reset, tokens, layout, components, prose, app`. All `webcompy.css` output lives in `@layer app`, overriding framework defaults (`components`, `layout`, `prose`) without `!important`, while unlayered `app.append_style()` remains highest priority for runtime theme/override injection.

## Migration Notes

- Delete `reactive-scoped-style` and `reactive-scoped-style-testing` specs upon archive, and update `ui-primitives` `Purpose` text from `class_name` to `cls`.
- Convert `scoped_style={...}` definitions in `docs_app/`, demos, `webcompy.ui` (`Spinner.scoped_style`), and templates into `StyleSheet` classes, `primitives.css`, or `css({...})` calls.
- Convert all `class_name=` / `class_<part>=` and `RouterLink(..., attrs={"class": ...})` usages in `docs_app/` and tests to `cls=` / `cls_<part>=`.
