---
title: Components
description: Define Light DOM components with @define_component(), zero-arg/keyword/positional props, slot() projection, lifecycle hooks, and cls/webcompy.css styling.
---

# Components

Components are the building blocks of a WebComPy user interface. In WebComPy, every component is a Python function decorated with `@define_component()` that returns an element tree and renders in the browser as a **Light DOM custom element** (no Shadow DOM).

Use components whenever you want a reusable piece of UI with its own props, slots, local reactive state, lifecycle hooks, or component-scoped styling with `webcompy.css`. If you prefer imperative top-down authoring over element trees, see [Flow UI](/documents/basic/flow-ui).

## At a glance

A component receives a `ComponentContext` and returns elements built with `webcompy.elements` (or `render_template()`):

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, h2, p


@define_component()
def GreetingCard(context: ComponentContext[dict[str, str]]):
    name = context.props.get("name", "World")
    return div(cls="card")[
        h2[f"Hello, {name}"],
        context.slots("default", fallback=lambda: p["Welcome to WebComPy."]),
    ]


# Render it inside another component:
GreetingCard(name="Alice")[
    p["Glad you are here."],
]
```

Calling `GreetingCard(...)` emits `<greeting-card webcompy-component="GreetingCard">...</greeting-card>` in both server-rendered HTML and the browser DOM.

## Defining components and tag names

`define_component` is a decorator factory — always call it with parentheses:

- **Derived tag name (default)**: calling `@define_component()` converts the PascalCase function name to kebab-case (`GreetingCard` → `<greeting-card>`, `TodoListPage` → `<todo-list-page>`).
- **Explicit tag name**: pass a tag positionally or by keyword when you want a different custom element tag:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import span


@define_component(custom_element_name="user-badge")
def Badge(context: ComponentContext[None]):
    return span["Member"]
```

Custom element names in the HTML specification must contain at least one hyphen and cannot use reserved names (such as `font-face`). Single-word function names like `App` derive `app` with no hyphen and raise `WebComPyComponentException` at definition time — rename the function to a multi-word PascalCase name (such as `TodoApp`) or pass `custom_element_name=` explicitly.

### Returning multiple roots

Because the custom element tag acts as a real DOM wrapper, a component can return a single element or a sequence (`list` or `tuple`) of elements without an extra wrapping `<div>`:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import h1, p


@define_component()
def ArticleHeader(context: ComponentContext[None]):
    return [
        h1["Release Notes"],
        p["Latest framework updates"],
    ]
```

## Calling components: props and `slot()` projection

Components support zero-argument, keyword, and single positional prop calls alongside unified `[...]` subscript children:

- **Zero-argument call**: `Badge()` passes `context.props = None`. Omit parentheses when only passing default/named slots: `PanelCard[p["Content"]]`.
- **Keyword props**: `GreetingCard(name="Alice")` assembles keyword arguments into a `dict` passed as `context.props`. The `slots` and `key` keywords are reserved.
- **Positional props**: `UserCard(user)` passes a single object (such as a `@dataclass`, `TypedDict`, or custom model) directly as `context.props` with full static type checking against `PropsType`. Positional and keyword props cannot be mixed (`TypeError`).
- **Unified `slot()` projection**: inside a component's `[...]` subscript, plain children populate the `"default"` slot while `slot()` declares named or lazy slots:

| Form | Evaluation timing | Purpose |
|---|---|---|
| `PanelCard[p["Body"]]` | Eager (re-derived on repeat reads) | Default slot content |
| `slot("header")[h2["Title"]]` | Eager (re-derived on repeat reads) | Named slot content |
| `slot("header", lambda: h2["Title"])` | Lazy (runs only when rendered) | Expensive or conditional named slot |
| `slot(lambda: p["Body"])` | Lazy (runs only when rendered) | Expensive or conditional default slot |

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, footer, header, section, slot, strong


@define_component()
def PanelCard(context: ComponentContext[dict[str, str]]):
    return section(cls="panel")[
        header[context.slots("header", fallback=lambda: strong[context.props["title"]])],
        div[context.slots("default")],
        footer[context.slots("footer", fallback=lambda: None)],
    ]


# Caller usage:
PanelCard(title="Overview")[
    slot("header")[strong["Custom Header"]],
    div["Main body content"],
    slot("footer", lambda: div["Rendered lazily when requested"]),
]
```

- Calling `context.slots(name)` multiple times for an eager slot (for example, inside a toggleable modal that opens, closes, and reopens) re-derives fresh nodes from `webcompy.elements` elements and components automatically. If an eager slot contains a node that cannot be re-derived, use lazy `slot(name, lambda: ...)` instead.
- `SlotEntry` objects are valid only directly inside a component subscript `[...]`; placing `slot(...)` inside an HTML element or returning it as a template root raises `WebComPyComponentException`.

## Lifecycle hooks

Register hooks inside component setup using decorators imported from `webcompy.components` (or the equivalent methods on `context`):

| Hook | Timing | Typical use |
|---|---|---|
| `@on_before_rendering` | Before initial render | Reset per-visit state, prepare data |
| `@on_after_rendering` | After render completes | Post-render work |
| `@on_mounted` | After wrapper connects to browser `document` | DOM measurement, focus, third-party widget init |
| `@on_unmounted` | After wrapper disconnects from `document` | Disconnect browser observers |
| `@on_before_destroy` | Before component disposal | Cancel timers, close manual subscriptions |

Both sync functions and `async def` coroutines are accepted:

```python
from webcompy.components import (
    ComponentContext,
    define_component,
    on_before_destroy,
    on_before_rendering,
    on_mounted,
)
from webcompy.elements import div


@define_component()
def StatusPanel(context: ComponentContext[None]):
    @on_before_rendering
    def prepare():
        print("Preparing status panel")

    @on_mounted
    def connected():
        print("Mounted into the browser document")

    @on_before_destroy
    def cleanup():
        print("Disposing component resources")

    return div["Status: ready"]
```

For document metadata inside page components, call `context.set_title("Page Title")` and `context.set_meta(key, {...})` during setup.

## Component styling and host display

Pass a static `ClassValue` through `@define_component(cls=...)` to style the host wrapper, or use `cls=` on elements inside the returned tree. `webcompy.css` compiles `css()` utilities and `StyleSheet` declarations into deterministic `.wc-<hash8>` selectors collected per `RenderContext` in `@layer app`:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet, css
from webcompy.elements import p


class InfoBannerStyles(StyleSheet):
    host = {
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md)",
        "padding": "var(--space-3)",
    }


@define_component(display="block", cls=InfoBannerStyles.host)
def InfoBanner(context: ComponentContext[None]):
    return p(cls=css(margin="0", font_weight="600"))["Heads up!"]
```

`ClassValue` accepts strings, signals, nested sequences, and `{class_token: bool | SignalBase[bool]}` mappings. Component-level `cls=` must be static; reactive `SignalBase` values raise `TypeError`.

### The `display` keyword argument and host wrappers

By default, custom element wrappers use `display: contents` (declared in `@layer components` via `[webcompy-component] { display: contents; }`) so they remain layout-transparent inside flex/grid parents and do not create an extra CSS box. Pass `display="block"` (or another `ComponentDisplay` value: `"inline"`, `"inline-block"`, `"flex"`, `"inline-flex"`, `"grid"`, `"inline-grid"`, `"flow-root"`, `"contents"`) on `@define_component(...)` to emit a zero-specificity `:where(.wc-<hash8>) { display: ...; }` rule in `@layer app`; author `cls` rules on the wrapper win regardless of first-seen order. `RouterLink(cls=...)`, `CodeBlock(cls, cls_pre, cls_copy)`, and `webcompy.ui` `cls`/`cls_<part>` hooks follow the same `ClassValue` model.

## Notes & caveats

- Always call `@define_component()` with parentheses; bare `@define_component` without parentheses is not supported.
- Component setup runs once per component mount, not on every reactive update. Read reactive state inside `webcompy.elements` bindings, `with reactive_view:`, templates, or `use_computed()` rather than expecting setup to re-execute.
- Do not register duplicate custom element tags in the same application — WebComPy rejects collisions at definition time.

## Next steps

- Prefer imperative top-down authoring? See [Flow UI](/documents/basic/flow-ui).
- See a minimal runnable component app in the [Hello World](/documents/examples/hello-world) example.
- Learn reactive conditionals and comprehensions in [Reactive View](/documents/basic/reactive-view).
- Learn how to write component views with HTML syntax in [HTML Templates](/documents/basic/template-html).
- Explore [Styling & Themes](/documents/basic/styling-and-themes) for `webcompy.css`, cascade layers, and theme tokens.
- For wrapper components forwarding dynamic slot mappings, see [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements).
- When you need `observed_attributes`, browser/test lifecycle nuances, or custom-element JavaScript interop, continue to [Custom Elements](/documents/advanced/custom-elements).
- Full API: [App & Components API](/documents/api/app-and-components).
