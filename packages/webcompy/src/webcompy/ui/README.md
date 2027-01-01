# webcompy.ui

First-party UI toolkit for WebComPy applications. This package provides the theme system, the `CodeBlock` component with a pluggable lexer protocol, and a set of CSS design tokens that the framework auto-serves at `/_webcompy-ui/`.

## Submodules

- `webcompy.ui.theme` — `Theme` enum (LIGHT/DARK/SYSTEM), `ThemeManager` (DI-managed), `use_theme()` composable, cookie persistence, and SSR-safe initial render.
- `webcompy.ui.code_block` — `CodeBlock` component, `highlight()` function, `Lexer` protocol, built-in lexers (Python, Bash, TOML), and a Pygments adapter skeleton.
- `webcompy.ui.headless` — behavior-only primitives: state management, ARIA roles/attributes, and focus logic with no visual styling.
- `webcompy.ui.components` — themed primitives composed from the headless layer, styled with the design tokens.
- `webcompy.ui._styles` — static CSS source files (`tokens.css`, `reset.css`, `layout.css`, `components.css`, `primitives.css`, `code-block.css`, `syntax-theme.css`, `prose.css`, `index.css`). The framework bundles them into content-hashed `/_webcompy-ui/index.<hash>.css` and optional `/_webcompy-ui/prose.<hash>.css` (controlled by `WebComPyAppConfig.use_prose_style`, enabled by default) and auto-injects them into the page head.

## UI primitives: the two-layer model

Reusable components ship in two layers with the same component name in each:

```
webcompy.ui.headless.Spinner     behavior core  (state, ARIA, focus; no styling)
webcompy.ui.components.Spinner   themed skin    (token-based defaults)
webcompy.ui.Spinner              the themed variant (default import path)
```

**Headless layer** — owns all behavior: state management, ARIA roles and attributes, keyboard interaction, and focus management. It never emits visual styles (colors, spacing, typography, borders, shadows, decorative animation); only structural CSS required by behavior (positioning, display toggling, visibility) is allowed. Interaction state is exposed on the DOM through `data-state` attributes with a per-component vocabulary (e.g. `data-state="loading"` for `Spinner`), so user CSS can react to state declaratively:

```css
.my-spinner[data-state="loading"] { /* user styling */ }
```

**Themed layer** — renders the corresponding headless component and adds default class names whose rules live in the shipped stylesheet (`primitives.css`, inside the `@layer components` cascade) and consume design tokens (`var(--color-*)`, `var(--space-*)`, ...). The themed layer carries zero behavior logic. `prefers-reduced-motion` is honored by themed components that animate.

**Styling hooks** — every component accepts `cls` (`ClassValue`) applied to its root element as DOM `class`. Multi-part components expose part-specific `cls_*` props (`cls_panel`, `cls_trigger`, ...). User classes are appended after framework and themed classes, register `CssClass` rules through `webcompy.css`, and update reactively; legacy class-name / part-class props raise `TypeError`:

```python
from webcompy.css import css
from webcompy.ui import Spinner          # themed (default)
from webcompy.ui.headless import Spinner  # headless, full control

Spinner({"label": "Loading data"})
Spinner({"label": "Loading data", "size": "lg"})
Spinner({"label": "Loading data", "cls": ["my-spinner", css(color="var(--color-accent)")]})
```

**Cascade note** — themed defaults live inside `@layer components`, while `webcompy.css` rules (`css()`, `StyleSheet`, `GlobalStyleSheet`, `keyframes()`) emit inside `@layer app` in the fixed six-layer order `reset, tokens, layout, components, prose, app`. Unlayered `app.append_style()` string/`Computed`/`PrePaintStyle` styles remain highest priority without `!important`.

## Registering a custom Lexer

Built-in coverage is intentionally small (Python, Bash, TOML). To add support for a new language — or to override the built-in lexers for higher accuracy — implement the `Lexer` protocol and register it during application startup.

```python
from webcompy.ui.code_block import Lexer, Token, TokenType, register_lexer
from webcompy.signal import SignalBase


class MyLexer(Lexer):
    name = "mylang"
    aliases: tuple[str, ...] = ("ml",)
    file_extensions: tuple[str, ...] = (".ml",)

    def tokenize(self, code: str) -> list[Token]:
        # ... custom tokenization ...
        return []


register_lexer(MyLexer())
```

After registration, `<MyLexer-instance>` is available via `get_lexer("mylang")` and `<CodeBlock lang="mylang" ... />` will use it.

## Opting into Pygments

The file `webcompy/ui/code_block/lexers/_adapters/_pygments.py` ships a complete Pygments adapter implementation. It is **not imported** by any other framework module by default, so adding Pygments to your project is opt-in:

1. Add Pygments to your dependencies: `uv add pygments`.
2. At application startup (e.g., in your `app.py`), import the adapter and register the languages you need:

    ```python
    from webcompy.ui.code_block.lexers._adapters._pygments import register_pygments_lexer

    register_pygments_lexer("javascript")
    register_pygments_lexer("typescript")
    ```

3. The Pygments lexer is registered with the same name Pygments uses, so `CodeBlock` automatically picks it up.

The dual-class output (`.tok-kw k`) means Pygments stylesheets work without any framework-side changes.

## Theme system

The `Theme` enum is `light`, `dark`, or `system`. `system` defers to the OS preference, implemented as a `@media (prefers-color-scheme: dark)` block in the reactive style generated by `ThemeManager` (see `webcompy.ui.theme._tokens`). The browser-side state is stored in a `webcompy-theme` cookie (1-year lifetime, `Path=/`, `SameSite=Lax`).

```python
from webcompy.ui.composables import use_theme
from webcompy.ui.theme import Theme

def MyComponent():
    signal, controller = use_theme()
    # signal.value is a Theme enum
    # controller.set(Theme.DARK), controller.toggle(), controller.cycle()
```

SSR safety is provided by reading the cookie server-side and passing the value to `app.create_render_context(path, initial_theme=...)`. The default when no cookie is present is `Theme.SYSTEM`.

## CSS design tokens

The framework bundles `webcompy/ui/_styles/index.css` (and separately `prose.css` when `use_prose_style=True`) into content-hashed files served at `/_webcompy-ui/index.<hash>.css` and `/_webcompy-ui/prose.<hash>.css`. The bundle declares `@layer reset, tokens, layout, components, prose, app;` and aggregates the individual stylesheets. Components reference tokens via `var(--*)` inside `webcompy.css` `StyleSheet` rules or inline `style={"--custom": ...}` custom properties.

Key tokens:

| Token | Purpose |
|-------|---------|
| `--color-bg`, `--color-bg-elevated`, `--color-bg-card` | Backgrounds |
| `--color-fg`, `--color-fg-muted`, `--color-fg-subtle` | Foregrounds |
| `--color-link`, `--color-link-hover`, `--color-accent`, `--color-on-accent` | Accents |
| `--color-border`, `--color-border-muted` | Borders |
| `--color-success`, `--color-danger`, `--color-warning` | Status |
| `--space-1` ... `--space-8` | Spacing scale |
| `--font-size-sm` ... `--font-size-2xl` | Type scale |
| `--font-sans`, `--font-mono` | Font families |
| `--radius-sm`, `--radius-md`, `--radius-lg` | Border radii |
| `--shadow-sm`, `--shadow-md`, `--shadow-lg` | Box shadows |
| `--tok-kw`, `--tok-str`, `--tok-num`, `--tok-comment`, `--tok-fn`, `--tok-builtin`, `--tok-decorator`, `--tok-op`, `--tok-punct`, `--tok-ident` | Syntax highlighting |

All tokens have light and dark variants; the dark variants are activated by `ThemeManager`'s injected `:root` CSS (direct overrides for `Theme.DARK` or `@media (prefers-color-scheme: dark)` for `Theme.SYSTEM`).
