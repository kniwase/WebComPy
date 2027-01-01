---
title: Styling & Themes
description: Style components with webcompy.css (css, StyleSheet, GlobalStyleSheet, keyframes), cls/ClassValue, the six-layer CSS cascade, app-level styles, and theme switching with use_theme().
---

# Styling & Themes

WebComPy combines pure-Python CSS authoring through `webcompy.css` with a fixed six-layer cascade and semantic design tokens so component styles stay encapsulated while remaining easy to override cleanly — without `!important` wars.

## At a glance

```python
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet, css
from webcompy.elements import div, h3


class FeatureBoxStyles(StyleSheet):
    box = {
        "padding": "var(--space-4)",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md)",
        "background": "var(--color-bg-card)",
    }
    title = {
        "margin": "0",
        "color": "var(--color-fg)",
    }


@define_component(display="block", cls=[FeatureBoxStyles.box, css(gap="var(--space-2)")])
def FeatureBox(context: ComponentContext[dict[str, str]]):
    return div[h3(cls=FeatureBoxStyles.title)[context.props["title"]]]
```

`cls` accepts recursive `ClassValue` values (`str`, `SignalBase`, nested sequences, `{class_token: bool | SignalBase[bool]}` mappings, `False`, and `None`) on DSL elements, components, `RouterLink`, `CodeBlock`, and `webcompy.ui` primitives.

## Authoring CSS with `webcompy.css`

Import from `webcompy.css` (`from webcompy import css as ...` is also available lazily). Rules authored with `webcompy.css` always emit inside `@layer app` and are collected per `RenderContext` only when referenced during rendering.

### `css()` — hashed utility classes

```python
from webcompy.css import css

card_cls = css(display="grid", gap="var(--space-3)", border_color="var(--color-border)")
```

- Property keys use `snake_case` and compile to `kebab-case`; custom properties starting with `--` stay verbatim.
- Keyword arguments override entries from an optional mapping.
- Output is a deterministic, immutable `CssClass` (`wc-<sha256-8>`) based on canonical declarations; empty input returns `CssClass("")`.
- Non-mapping inputs, non-string keys, and non-scalar values raise `TypeError`.

### `css.raw()` — verbatim rules in the app layer

```python
from webcompy import css

css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")
```

`css.raw()` accepts a CSS string, ignores blank text, deduplicates identical blocks, escapes `</style>` during serialization, and is a no-op outside an active `RenderContext`. Non-string inputs raise `TypeError`. Use `webcompy.css` (`css.raw`) instead of template `<style>` tags.

### `StyleSheet` — declarative component styles

```python
from webcompy.css import StyleSheet


class CardStyles(StyleSheet):
    card = {
        "padding": "var(--space-3)",
        "&:hover": {
            "border-color": "var(--color-accent)",
        },
        "@media (max-width: 640px)": {
            "padding": "var(--space-2)",
        },
    }
```

Every public class attribute holding a declaration mapping compiles to a deterministic `CssClass` with a `.wc-<hash8>` selector. Nested `&:hover` / `:hover`, `&` parent references, and `@media`, `@container`, and `@supports` blocks are supported; inherited rules are preserved. Methods, docstrings, and underscore-prefixed names are ignored.

### `GlobalStyleSheet` — app-wide rules

```python
from webcompy.css import GlobalStyleSheet


class AppGlobalStyles(GlobalStyleSheet):
    styles = {
        "body": {"margin": "0", "background": "var(--color-bg)"},
        "a:focus-visible": {"outline": "2px solid var(--color-accent)"},
        "@font-face": {
            "font-family": "Brand",
            "src": 'url("/fonts/brand.woff2") format("woff2")',
            "font-display": "swap",
        },
    }
```

Global selectors (`:root`, `body`, elements, pseudo-classes, and `@font-face`, `@property`, `@page`, and `@counter-style` at-rules) compile verbatim into `@layer app` without class hashing. Register a `GlobalStyleSheet` subclass or instance with `app.append_style(AppGlobalStyles)`; it is deduplicated on the app and emitted in each `RenderContext`.

### `keyframes()` — deterministic animations

```python
from webcompy.css import css, keyframes

fade = keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})
animated_cls = css(animation=f"{fade} 150ms ease-out")
```

`keyframes()` may be called at module scope and returns `wc-kf-<hash8>`. The matching `@keyframes` rule is emitted into `@layer app` when a rendered rule references the name; empty frames raise `ValueError`.

## Host wrappers, `display=`, and critical CSS

`@define_component(display="block")` adds a zero-specificity `:where(.wc-<hash8>) { display: block; }` rule in `@layer app` to the `<component-name webcompy-component="...">` host wrapper. Author classes passed through `@define_component(cls=...)` or element `cls=` are appended after that token, so author rules win regardless of first-seen order. `cls=` on `@define_component` must be static (reactive `SignalBase` values raise `TypeError`) and applies across element, fragment, text, and `Teleport` roots.

Critical CSS collection is per `RenderContext`:

- Referenced `CssClass` rules are collected in deterministic first-seen order.
- SSR/SSG emits `<style data-webcompy-css>` after the framework stylesheet layer declaration and omits it when no `webcompy.css` rule was referenced.
- Browser hydration adopts existing rules and CSR injects each rule ID once.
- No legacy CID DOM attributes or per-component CID style elements are emitted.

## Reactive per-instance styling with CSS custom properties

Bind signals to CSS custom properties through an element's inline `style` mapping:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div
from webcompy.signal import Signal


class SwatchStyles(StyleSheet):
    box = {"background": "var(--swatch-color)", "width": "2rem", "height": "2rem"}


@define_component()
def Swatch(context: ComponentContext[None]):
    accent = Signal("#2563eb")
    return div(cls=SwatchStyles.box, style={"--swatch-color": accent})[" "]
```

Changing the signal updates only the inline custom property. Setting it to `None`, `False`, or `""` removes that property; `<style data-webcompy-css>` is not regenerated. This replaces runtime reactive scoped stylesheets.

## How the CSS `@layer` cascade works

WebComPy declares an explicit cascade layer order at the top of the bundled, content-hashed `/_webcompy-ui/index.<hash>.css` (which concatenates `tokens.css`, `reset.css`, `layout.css`, `components.css`, `primitives.css`, `code-block.css`, and `syntax-theme.css`, with zero `@import url()` directives) and the separate prose bundle:

```text
Lowest priority                                                           Highest priority
------------------------------------------------------------------------------------------
reset  -->  tokens  -->  layout  -->  components  -->  prose  -->  app  -->  unlayered CSS
```

| Layer | What lives here |
|---|---|
| `reset` | Box-sizing and minimal base defaults |
| `tokens` | Semantic CSS variables (`--color-*`, `--space-*`, `--radius-*`, `--font-*`) |
| `layout` | Layout primitives and page structure defaults |
| `components` | First-party `webcompy.ui` themed component styles and `CodeBlock` styles |
| `prose` | `.prose` typography rules from the separate bundled `/_webcompy-ui/prose.<hash>.css` (enabled by default via `WebComPyAppConfig(use_prose_style=True)`; set `use_prose_style=False` to opt out — no manual head link needed) |
| `app` | All `webcompy.css` rules (`css()`, `css.raw()`, `StyleSheet`, `GlobalStyleSheet`, `keyframes()`) |
| Unlayered | Global stylesheets linked after framework styles and `app.append_style(str | Computed[str] | PrePaintStyle)` |

Because unlayered CSS outranks every `@layer` rule regardless of selector specificity, global rules in static stylesheets linked after the framework bundle or injected with `app.append_style(...)` override framework and application defaults cleanly without specificity escalation.

## Switching light, dark, and system themes with `use_theme()`

First-party design tokens adapt automatically when the active theme changes between `Theme.LIGHT`, `Theme.DARK`, and `Theme.SYSTEM` (which tracks the OS `prefers-color-scheme` media query). Use `use_theme()` from `webcompy.ui.theme`:

```python
from webcompy import use_computed
from webcompy.components import ComponentContext, define_component
from webcompy.elements import button
from webcompy.ui.theme import Theme, use_theme


@define_component()
def ThemeSwitchButton(context: ComponentContext[None]):
    theme_signal, controller = use_theme()

    label = use_computed(lambda: f"Theme: {theme_signal.value.value}")

    return button(type="button", on_click=lambda _ev: controller.cycle())[label]
```

`controller` offers three methods:

- `controller.set(Theme.DARK)` — set an explicit `Theme` (`LIGHT`, `DARK`, or `SYSTEM`).
- `controller.toggle()` — alternate between `LIGHT` and `DARK`.
- `controller.cycle()` — step `LIGHT` → `DARK` → `SYSTEM` → `LIGHT`.

Using semantic token variables such as `var(--color-bg)`, `var(--color-bg-card)`, `var(--color-fg)`, `var(--color-border)`, and `var(--color-accent)` in your own CSS ensures custom components switch themes alongside `webcompy.ui` components.

When theme persistence is enabled (the default), `ThemeManager` attaches a synchronous pre-paint cookie style binding to the document `<head>`. Saved choices in the `webcompy-theme` cookie apply before the first paint even on static SSG pages before Pyodide loads, eliminating theme flash without writing custom JavaScript. For custom persisted token sets (`cookie`, `local_storage`, or `session_storage`), see `pre_paint_vars()` and `use_pre_paint_style()` in [Styling Deep Dive](/documents/advanced/styling-deep-dive).

## App-level stylesheets and head links

Include external or static stylesheets via `app.set_head({"link": [...]})` and inject inline global CSS at app setup with `app.append_style(...)`:

```python
app.set_head(
    {
        "title": "My App",
        "link": [
            {"rel": "stylesheet", "href": "/styles/app.css"},
        ],
    }
)
app.append_style(":root { --color-accent: #2563eb; }")
```

`str`, `Computed[str]`, and `PrePaintStyle` values emit unlayered `<style data-webcompy-dynamic="{idx}">` elements, while `GlobalStyleSheet` subclasses/instances emit in `@layer app`. Passing any other type raises `TypeError`.

Files under `static/**/*.css` are served under their content hash instead of their natural path. Keep writing natural paths such as `/styles/app.css` in `app.set_head()` — HTML generation normalizes the stylesheet (relative `url()` references rewritten to `{base_url}...` and relative `@import` edges between static CSS files resolved to hashed URLs) and rewrites the link to `{base_url}_webcompy-static/styles/app.<hash>.css` with no `?v=` query string. The unhashed static CSS files are excluded from generated output and return 404. From dynamic or component code, build the serving URL with `resolve_static_asset_url(path)` (backed by DI / `#wc-manifest.static_assets`) instead of hard-coding the natural path. Static HTML files under `static/` can reference the framework bundles with the `__WEBCOMPY_UI_INDEX_CSS__` and `__WEBCOMPY_UI_PROSE_CSS__` placeholders. Hashed `/_webcompy-static/*` CSS (like the hashed `/_webcompy-ui/*` bundles) emits `Cache-Control: public, max-age=31536000, immutable` in prod/prebuilt/SSG serving and `no-cache, must-revalidate` in dev mode.

## Notes & caveats

- Use `cls` rather than `class` / `class_` on DSL elements and components; `class_` remains available on HTML elements as an alias for `class` when needed, and legacy `class_name` / `class_*` props on `webcompy.ui` and `CodeBlock` raise `TypeError`.
- `webcompy.css` rules are based on immutable `CssClass` tokens and plain CSS selectors. Author a nested selector under a `StyleSheet` class or use `GlobalStyleSheet` when you need descendant or element selectors. Descendant selectors match the entire DOM subtree below the class token, including elements owned by nested components; prefer direct `cls=Styles.token` assignments on each element when strict component boundaries are required.
- `use_theme()` requires WebComPy's theme manager to be active in the app DI scope (provided automatically by `WebComPyApp` unless explicitly disabled in `WebComPyAppConfig(theme=...)`).

## Next steps

- Review how `webcompy.ui` uses design tokens and cascade layers in [UI Primitives](/documents/ui/primitives).
- See host wrapper and `display` rules in [Custom Elements](/documents/advanced/custom-elements).
- Continue to [Styling Deep Dive](/documents/advanced/styling-deep-dive) for `StyleSheet` nesting, reactive custom properties, `GlobalStyleSheet`, pre-paint styles, and the full cascade model.
- Full API: [App & Components API](/documents/api/app-and-components) and [UI & Theme API](/documents/api/ui).
