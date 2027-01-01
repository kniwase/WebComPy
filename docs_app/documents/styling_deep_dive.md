---
title: Styling Deep Dive
description: Master WebComPy's six-layer CSS cascade, webcompy.css authoring, reactive CSS custom properties, critical CSS collection, unlayered app.append_style(), GlobalStyleSheet, pre-paint styles, and component host styling.
---

# Styling Deep Dive

Beyond single-declaration utility classes and design tokens, `webcompy.css` provides declarative `StyleSheet` classes, app-wide `GlobalStyleSheet` rules, deterministic `keyframes()`, raw CSS blocks, and reactive CSS custom properties. This guide covers the full cascade model, how critical CSS is collected per render context, and how to combine layered application styles with unlayered app-level overrides.

## The full CSS `@layer` cascade model

Framework UI CSS ships as two bundled, content-hashed files (SHA-256[:8]). `/_webcompy-ui/index.<hash>.css` concatenates `tokens.css`, `reset.css`, `layout.css`, `components.css`, `primitives.css`, `code-block.css`, and `syntax-theme.css` in that order, with the explicit layer order `@layer reset, tokens, layout, components, prose, app;` at the top and zero `@import url()` directives. `/_webcompy-ui/prose.<hash>.css` is a separate bundle, enabled by default via `WebComPyAppConfig(use_prose_style=True)` (set `use_prose_style=False` to opt out — no manual head link needed). The unhashed logical bundle names and the individual source CSS files (such as `tokens.css` and `layout.css`) are no longer served or emitted and return 404. Together, the framework stylesheets declare the layer order as follows:

```text
@layer reset, tokens, layout, components, prose, app;

Lowest priority                                                                      Highest priority
────────────────────────────────────────────────────────────────────────────────────────────────────
reset ──► tokens ──► layout ──► components ──► prose ──► app ──► Unlayered CSS
                           │            │                  │
                           │            │                  ├─ webcompy.css rules
                           │            │                  │  (css(), css.raw(), StyleSheet,
                           │            │                  │   GlobalStyleSheet, keyframes())
                           │            └─ webcompy.ui themed defaults + CodeBlock
                           └─ layout primitives
```

Because **unlayered rules always outrank any `@layer` rule in CSS**, `app.append_style(...)` with a `str`, `Computed[str]`, or `PrePaintStyle` beats every layered framework and application rule cleanly regardless of selector specificity — no `!important` needed. `GlobalStyleSheet` passed to `app.append_style(...)` is intentionally layered into `app` instead.

Ordering guarantees across SSR and the browser:

- **SSR/SSG `<head>` emission**: HTML generation writes `<style data-webcompy-css>` after the framework stylesheet declaring the six-layer order — either the `<link rel="stylesheet" href=".../_webcompy-ui/index.<hash>.css">` tag (plus the hashed prose bundle link when `use_prose_style=True`) or, in `single_file=True` builds, the inline `<style data-webcompy-index-css>` element (plus `<style data-webcompy-prose-css>` when prose is enabled). The element is omitted when the render context collected zero `webcompy.css` rules.
- **Browser default component style**: Even on apps that do not link the bundled index stylesheet, WebComPy injects `<style id="webcompy-component-defaults">@layer components { [webcompy-component] { display: contents; } }</style>`, and `@define_component(display=...)` emits a zero-specificity `:where(.wc-<hash8>)` rule inside `@layer app` so author `cls` rules always win regardless of order.
- **Hydration adoption and CSR injection**: During hydration, existing `<style data-webcompy-css>` content is adopted and matching rule bodies are not duplicated; client-side renders inject any newly referenced rule IDs once.

User-authored `static/**/*.css` files use the same content-hashed model: they are normalized (relative `url()` references rewritten to `{base_url}...`, and relative `@import` edges between static CSS files resolved to hashed URLs) and emitted as `/_webcompy-static/<orig_dir>/<stem>.<hash>.css`, while the unhashed static CSS files are excluded from generated output and return 404. Keep writing natural paths such as `/styles/components.css` in `app.set_head()` — HTML generation rewrites them to the hashed URL under `{base_url}_webcompy-static/...` with no `?v=` query string — and use `resolve_static_asset_url(path)` from dynamic/component code (backed by DI / `#wc-manifest.static_assets`). Static HTML files under `static/` can reference the framework bundles with the `__WEBCOMPY_UI_INDEX_CSS__` and `__WEBCOMPY_UI_PROSE_CSS__` placeholders. Hashed `/_webcompy-ui/*` and `/_webcompy-static/*` CSS emits `Cache-Control: public, max-age=31536000, immutable` in prod/prebuilt/SSG serving and `no-cache, must-revalidate` in dev mode.

## Authoring styles with `webcompy.css`

### `css()` declarations

`css(declarations=None, /, **kwargs)` compiles declarations into an immutable hashed `CssClass` (`wc-<hash8>`):

```python
from webcompy.css import css

panel = css(
    {"--panel-accent": "var(--color-accent)"},
    display="grid",
    gap="var(--space-3)",
    padding="var(--space-4)",
)
```

Property names are normalized from `snake_case` to `kebab-case`; keys starting with `--` are preserved verbatim. Keyword arguments override matching values from the optional mapping. Values must be strings, integers, or floats; invalid mappings/keys/values raise `TypeError`. Empty input returns `CssClass("")` and emits nothing.

### `css.raw()` blocks

`webcompy.css` (`from webcompy import css`) also exposes `css.raw(text)` for verbatim CSS that needs custom combinators, pseudo-selectors, or at-rules:

```python
from webcompy import css

css.raw("""
.custom-grid > :nth-child(2n) {
    opacity: 0.9;
}
""")
```

Blank input and calls outside an active `RenderContext` are no-ops, identical blocks are emitted once, and `</style>` sequences are escaped when serialized. Non-string input raises `TypeError`.

### `StyleSheet` subclasses

`StyleSheet` compiles public class-level declaration mappings into deterministic `CssClass` attributes:

```python
from webcompy.css import StyleSheet


class CardStyles(StyleSheet):
    root = {
        "padding": "var(--space-4)",
        "border-radius": "var(--radius-md)",
        "background": "var(--color-bg-card)",
        "&:hover": {
            "border-color": "var(--color-accent)",
        },
        "@media (max-width: 640px)": {
            "padding": "var(--space-2)",
        },
    }

    title = {
        "font-size": "var(--font-size-lg)",
        "color": "var(--color-fg)",
    }
```

Nested selectors may use `&` (for example `&:hover` or `& > .child`), pseudo-class shorthands (`:hover`), attribute selectors, and `@media`, `@container`, or `@supports` blocks. Subclasses inherit base rules; methods, docstrings, and underscore-prefixed attributes are ignored.

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, h2


@define_component(cls=CardStyles.root)
def CardPanel(context: ComponentContext[None]):
    return div[h2(cls=CardStyles.title)["Styled panel"]]
```

### `GlobalStyleSheet` app-wide rules

```python
from webcompy.css import GlobalStyleSheet


class AppGlobalStyles(GlobalStyleSheet):
    styles = {
        ":root": {"--brand-radius": "10px"},
        "body": {"margin": "0", "background": "var(--color-bg)"},
        "a:focus-visible": {"outline": "2px solid var(--color-accent)"},
        "@font-face": {
            "font-family": "Brand",
            "src": 'url("/fonts/brand.woff2") format("woff2")',
            "font-display": "swap",
        },
    }
```

`GlobalStyleSheet` keeps authored selectors and at-rules verbatim and emits them inside `@layer app` without hashing class names. Provide either a subclass or an instance to `app.append_style(AppGlobalStyles)`; the app deduplicates the compiled CSS and emits it in every `RenderContext` for that app.

### `keyframes()` animations

```python
from webcompy.css import css, keyframes

fade_in = keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})
animated_badge = css(animation=f"{fade_in} 150ms ease-out")
```

`keyframes()` can run at module scope without an active `RenderContext` and returns a deterministic `wc-kf-<hash8>` name. The compiled `@keyframes` rule is collected only when a rendered rule references the name. Empty frame mappings raise `ValueError`.

## Reactive component styles via CSS custom properties

For per-instance dynamic values, bind signals to inline CSS custom properties with `style={"--name": signal}` and consume them from `webcompy.css` rules:

```python
from webcompy import use_state
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div


class ProgressStyles(StyleSheet):
    track = {"width": "12rem", "height": "0.5rem", "background": "var(--color-bg-elevated)"}
    fill = {"height": "100%", "width": "var(--fill-width)", "background": "var(--color-accent)"}


@define_component()
def ProgressMeter(context: ComponentContext[None]):
    percent = use_state(lambda: "40%")
    return div(cls=ProgressStyles.track)[
        div(cls=ProgressStyles.fill, style={"--fill-width": percent})
    ]
```

How it behaves:

- **Inline update only**: When `percent` changes, WebComPy updates the element's inline custom property without re-rendering the component tree or regenerating `<style data-webcompy-css>`.
- **Removal sentinels**: Setting a bound custom property to `None`, `False`, or `""` removes that declaration from the inline `style` attribute while preserving other declarations.
- **Critical CSS stability**: Signal updates to inline custom properties never mutate the collected stylesheet text, keeping SSR/hydration CSS stable.
- **No runtime stylesheet injection**: Use `StyleSheet`/`css()` for static rule shapes and bind dynamic values through custom properties instead of generating CSS text at runtime.

## Unlayered app styles: `append_style`, `reactive_style`, `reactive_block`

To inject global rules or app-wide reactive design tokens, use `app.append_style(...)` together with the helpers in `webcompy.app` / `webcompy.app.styles`:

```python
from webcompy.app import WebComPyApp, reactive_block, reactive_style
from webcompy.signal import Computed, Signal

accent_color = Signal("#0969da")
body_fg = Signal("#111827")

app = WebComPyApp(root_component=AppRoot)

# 1. Reactive CSS custom properties on :root
app.append_style(
    reactive_style(
        ":root",
        {
            "--color-accent": accent_color,
            "--surface-radius": "8px",
            "--badge-bg": lambda: accent_color.value,
        },
    )
)

# 2. Arbitrary reactive CSS declarations block
app.append_style(
    reactive_block(
        "body",
        Computed(lambda: f"  color: {body_fg.value};"),
    )
)
```

Each `str`, `Computed[str]`, or `PrePaintStyle` passed to `app.append_style(...)` emits `<style data-webcompy-dynamic="{idx}">` into `<head>` **without** any `@layer` wrapper, making it highest-priority unlayered CSS. `app.append_style(GlobalStyleSheetSubclassOrInstance)` instead registers `@layer app` rules on the app instance and does not consume a `data-webcompy-dynamic` index slot. Calling `app.append_style(123)` or any other unsupported type raises `TypeError`. Dynamic style subscriptions clean up automatically when `RenderContext.dispose()` runs.

## Persisted zero-FOIT styles: `pre_paint_vars`, `PrePaintStyle`, `use_pre_paint_style`

When theme or UI customization (accent colors, density, contrast mode) is persisted in browser storage, applying it only after Pyodide boots causes a visible flash of the default styles on static/SSG pages. `pre_paint_vars()` and `PrePaintStyle` resolve a persisted variant **synchronously in `<head>` before First Paint** without requiring user-authored JavaScript:

```python
from webcompy.app import WebComPyApp, pre_paint_vars, use_pre_paint_style
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, option, select

accent_style = pre_paint_vars(
    key="accent",
    variants={
        "ocean": {"--color-accent": "#0969da"},
        "amber": {"--color-accent": "#d97706"},
    },
    default="ocean",
    storage="local_storage",  # "cookie" | "local_storage" | "session_storage"
)


@define_component()
def AccentSwitcher(context: ComponentContext[None]):
    accent = use_pre_paint_style(accent_style)

    return select(bind=accent)[
        option(value="ocean")["Ocean"],
        option(value="amber")["Amber"],
    ]


app = WebComPyApp(root_component=AccentSwitcher)
app.append_style(accent_style)
```

How it works across SSR, SSG, and hydration:

- **Pre-paint head emission**: Each registered `PrePaintStyle` emits `<style data-webcompy-dynamic="{idx}" data-webcompy-ssr-variant="{variant}">` followed by one shared inline `<script>` block ordered ahead of any `<link>` stylesheets. On page load, the script reads the configured storage backend and updates `<style>.textContent` before painting.
- **Zero-mismatch hydration**: During browser hydration, `use_pre_paint_style(spec)` initially holds the SSR-baked variant (read from `data-webcompy-ssr-variant`), keeping DOM adoption matched, and syncs to the stored browser variant in a post-hydration callback before `HeadElement._render()` runs — never reverting already pre-painted styles.
- **SSR cookie parity**: When `storage="cookie"`, SSR reads the incoming request's cookie via `CookiePort` so server HTML matches the browser state directly. Writing to the returned `Signal[str]` updates `<style>` reactively and persists to storage (`json.dumps` for web storage, configured `cookie_max_age` and `cookie_samesite` for cookies).
- **Escape hatch for arbitrary JS**: If a third-party script or non-CSS DOM attribute (such as `data-*` classes on `<html>`) must run before first paint, use `PluginScript(..., pre_paint=True)` or `app.append_script(..., in_head=True, pre_paint=True)` documented in [Plugins](/documents/advanced/plugins).

## Incremental critical CSS & lazy routes

Instead of concatenating one monolithic stylesheet, each `RenderContext` owns an isolated critical CSS collector:

- Only `webcompy.css` rules referenced by rendered components/elements are collected, in first-seen order. Navigating to a `lazy()` route collects the newly rendered route's rules and appends them idempotently to the managed `<style data-webcompy-css>` element.
- Repeated renders in the same browser context reuse the existing `<style data-webcompy-css>` element and never duplicate rule bodies.
- Across SSR/SSG requests, independent render contexts collect only their own route's rules, so generated pages remain byte-identical regardless of route generation order and lazily imported layout/component styles travel with the pages that render them.

## Advanced host-wrapper styling patterns

Every `@define_component()` component has a named Light DOM wrapper (`<my-card>`). Passing `cls=` on `@define_component(cls=...)` styles that host wrapper directly, while `cls=` on elements inside the component styles descendants:

```python
from webcompy import use_computed, use_state
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div


class AccordionCardStyles(StyleSheet):
    host = {
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
    }
    expanded = {
        "border-color": "var(--color-accent)",
    }


@define_component(display="block", cls=[AccordionCardStyles.host, AccordionCardStyles.expanded])
def AccordionCard(context: ComponentContext[None]):
    opened = use_state(lambda: False)
    return div(cls={"inner": True, "is-open": opened})["..."]
```

Use `cls={token: signal}` mappings or `cls=[...]` sequences to reactively add or remove classes on any element. `cls` is also supported by `RouterLink` (ordered before `active_class`), `Router` / `SubRouter` route helpers (`page`, `add_page`, `layout`, `not_found`), `CodeBlock` (`cls`, `cls_pre`, `cls_copy`), and every `webcompy.ui` primitive (`cls`, `cls_<part>`) with user classes appended after framework/themed defaults.

Display and cascade precedence on the wrapper is strictly ordered: framework default (`[webcompy-component] { display: contents; }` in `components`) < `@define_component(display=...)` (`:where(.wc-<hash8>)` in `app`, zero specificity) < author `cls` rules in `app` < unlayered `app.append_style(...)`.

## Pitfalls

- **`use_pre_paint_style(spec)` without registration raises `LookupError`**: Always call `app.append_style(spec)` before components invoke `use_pre_paint_style(spec)`. Setting an unknown variant string on the returned `Signal[str]` logs a warning, skips storage writes, and falls back to `spec.default` CSS.
- **Reactive `SignalBase` in `@define_component(cls=...)` raises `TypeError`**: Component-level `cls` is resolved once at definition time. Compute dynamic host classes with a reactive `cls` mapping on an element or pass `cls` on `RouterLink` instead.
- **Legacy `class_name` / `class_*` props raise `TypeError`**: `webcompy.ui`, `CodeBlock`, `RouterLink`, and template tags use `cls` / `cls_<part>` and reject the retired prop names at runtime.
- **Global unlayered overrides trump layered component styles**: Because `app.append_style("...")` emits unlayered CSS, generic selectors (like `button { ... }`) added there override every `webcompy.css` rule inside `@layer app`. Keep `app.append_style` focused on `:root` tokens or intentional top-level overrides; use `GlobalStyleSheet` when you want app-wide rules to remain layerable alongside component styles.

## Next steps

- Revisit theme switching with `use_theme()` and `webcompy.css` utility classes in [Styling & Themes](/documents/basic/styling-and-themes).
- Review custom-element wrapper behavior and `display` options in [Custom Elements](/documents/advanced/custom-elements).
- Pair box-generating wrapper styles with enter/leave animations in [Transition](/documents/advanced/transition).
- Inspect how first-party design tokens structure the `components` layer in [UI Primitives](/documents/ui/primitives).
- Full API: [App & Components API](/documents/api/app-and-components) and [UI & Theme API](/documents/api/ui).
