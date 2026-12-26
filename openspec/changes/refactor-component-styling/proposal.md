# Proposal: Replace `scoped_style` with Unified `webcompy.css` Styling and Unify `cls` Styling Hooks

## Why

WebComPy currently relies on `scoped_style`, `reactive_scoped_style`, `css_text`, and per-node `webcompy-cid-*` stamping via a runtime CSS rewriter, while class hooks are split between `cls` (`ClassValue`) in `webcompy.elements` and legacy `str`-only `class_name` / `class_<part>` props in `webcompy.ui` (with `RouterLink` and `CodeBlock` lacking `cls`).

Replacing `scoped_style` with `webcompy.css` (`css()`, `css.raw()`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), per-`RenderContext` Critical CSS collection, the 6-layer cascade (`reset, tokens, layout, components, prose, app`), and a single `cls` / `cls_<part>: ClassValue` contract across `@define_component`, `RouterLink`, `CodeBlock`, and `webcompy.ui` unifies styling under one typed Python DSL.

## What Changes

- **Abolish legacy `scoped_style` & `class_name` surfaces (clean break, no aliases)**:
  - Remove `ComponentGenerator.scoped_style`, `LazyComponent.scoped_style`, `reactive_scoped_style` (`_reactive_scoped_style.py`), `ComponentContext.use_reactive_scoped_style` / `remove_reactive_scoped_style`, `css_text`, `css_text_template`, `_css_parser.py`, `_css_template.py`, `_css_utils.py`, `AppDocumentRoot.scoped_styles`, `WebComPyApp.scoped_styles`, `RenderContext.scoped_styles`, and all `webcompy-cid-*` DOM attribute stamping (retaining internal hydration transfer IDs in `signal-value-transfer`).
  - Remove `class_name` and `class_<part>` prop names across all `webcompy.ui` headless and themed components without legacy compatibility aliases (raising `TypeError` when passed).
- **Introduce `webcompy.css` & public recursive `ClassValue`**:
  - `css(declarations)` / `css(**props)` returns a deterministic SHA-256-hashed `CssClass` (`wc-<hash8>`, `str`-compatible) and registers its CSS rule in `@layer app` when rendered.
  - `css.raw(css_string)` registers raw selector rules inside `@layer app`.
  - `StyleSheet` declarative subclass maps attribute names to deterministic `CssClass` attributes with pseudo-selector (`&:hover`, `:focus-visible`) and `@media` / `@container` / `@supports` nesting.
  - `GlobalStyleSheet` declarative subclass (accepted as subclass or instance in `app.append_style(...)` and `WebComPyApp(..., styles=[...])`) registers global selectors (`:root`, `body`, tag/class selectors, and `@font-face`/`@property`/`@page`/`@counter-style`) into `@layer app`.
  - `keyframes(frames)` registers deterministic `@keyframes` (`wc-kf-<hash8>`) rules and returns the animation name, collecting into `RenderContext` when referenced by a rendered rule.
  - Export `ClassValue` from `webcompy.elements` (`__all__`), supporting recursive sequences (`[framework_cls, themed_cls, user_cls]`) and collecting referenced `CssClass` rules into the active `RenderContext`.
- **Unify `cls` & `cls_<part>` across components, routing, and `webcompy.ui`**:
  - Add `@define_component(cls=...)` (and forward `cls=` on `Router`/`SubRouter` `page`, `add_page`, `layout`, and `not_found`) accepting static `ClassValue` applied onto the component's custom-element host wrapper (`<tag-name webcompy-component>`) after any `display` rule (uniformly for single-element, `FragmentElement`, text, and `Teleport` roots).
  - Add `cls: ClassValue = None` to `RouterLink` (preserved across `[...]` subscripting and composed ahead of `active_class`).
  - Add `cls: ClassValue`, `cls_pre: ClassValue`, and `cls_copy: ClassValue` to `CodeBlock`.
  - Unify all 23 existing `webcompy.ui` headless and themed component pairs (across 22 modules, including `Radio` and `RadioGroup`) on `cls: ClassValue` for the root element and `cls_<part>: ClassValue` (such as `cls_panel`, `cls_trigger`, `cls_header`, `cls_menu`) for multi-part sub-elements.
- **Per-`RenderContext` Critical CSS**: Collect only CSS rules referenced during a render into each `RenderContext` (no global mutable style registry), emitting `<style data-webcompy-css>` in SSR (omitted when zero rules are collected) and idempotently injecting rules in CSR.
- **Update CSS cascade architecture**: Replace the 5-layer cascade (`webcompy-scope`) with the fixed 6-layer order `reset, tokens, layout, components, prose, app`, keeping dynamic `str`/`Computed[str]`/`PrePaintStyle` `app.append_style()` rules unlayered.
- **Migrate in-repo callers**: Migrate `docs_app/` (including `components/`, `layout/`, `pages/`, `templates/`, `static/_demos/`, `documents/`, `docs_search_index.py`), `templates/`, `packages/webcompy-cli/src/webcompy_cli/template_data/`, `packages/webcompy/src/webcompy/ui/README.md`, `tests/`, and `e2e/` from `scoped_style`, `class_name`/`class_<part>`, and `RouterLink(..., attrs={"class": ...})` to `webcompy.css`, `cls`/`cls_<part>`, and inline reactive CSS custom properties (`style={"--var": signal}`).

## Known Issues Addressed

- **Component IDs use `hashlib.md5(component_name)`**: This change removes `webcompy-cid-*` DOM stamping and uses SHA-256 (truncated to 8 hex chars) for `webcompy.css` rule hashes (`wc-<hash8>`, `wc-kf-<hash8>`). Replacing `hashlib.md5` on the internal hydration transfer id (`<component_hash>#<ordinal>` in `REQ-SIGXFER-005`) is explicitly deferred to preserve compatibility with existing hydration tests and baselines until a dedicated change.

## Behavior Boundaries Affected

- `api`: Removes `ComponentGenerator.scoped_style`, `LazyComponent.scoped_style`, `reactive_scoped_style`, `use_reactive_scoped_style`, `remove_reactive_scoped_style`, `css_text`, `css_text_template`, `AppDocumentRoot.scoped_styles`, and `class_name`/`class_<part>` UI props; exports `ClassValue` from `webcompy.elements`; adds `webcompy.css` (`css`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`), `@define_component(cls=...)`, route decorator `cls=`, `RouterLink(cls=...)`, `CodeBlock(cls=..., cls_pre=..., cls_copy=...)`, unified `cls`/`cls_<part>: ClassValue` across `webcompy.ui`, and `app.append_style(GlobalStyleSheet)`.
- `contract`: Fixed CSS cascade order changes to `reset, tokens, layout, components, prose, app`; `webcompy-cid-*` attributes are no longer emitted; SSR and CSR emit `<style data-webcompy-css>` per `RenderContext`.
- `end-user`: Rich recursive and reactive `cls` composition renders deduplicated DOM `class` tokens (omitting empty `class`) and updates host wrapper display overrides via `@layer app`.

## Non-goals

- Implementing the new `webcompy.ui` layout or design-system stylesheets (covered by `feat-ui-design-system-and-layout`).
- Providing legacy compatibility shims or aliases for `scoped_style`, `reactive_scoped_style`, `class_name`, or `class_<part>`.
- Replacing MD5 on internal hydration transfer IDs (`REQ-SIGXFER-005`; deferred).
