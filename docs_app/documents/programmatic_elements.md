---
title: Programmatic & Low-Level Elements
description: Build dynamic element trees, explicit reactive control flow, custom DOM event bindings, and programmatic slot forwarding for plugins, libraries, and non-.py environments.
---

# Programmatic & Low-Level Elements

Standard WebComPy applications author views with `webcompy.html` (`tag(**attrs)[children]`, `slot()`) and `with reactive_view:`. This Advanced guide covers the lower-level runtime primitives underneath that syntax for plugin authors, headless UI library builders, metaprogramming code, non-`.py` execution environments, and framework contributors.

## When to use low-level primitives

Use these APIs only when declarative Python view syntax cannot express the structure directly:

- Generating HTML tags or attribute dictionaries dynamically from runtime configuration or CMS schemas.
- Building N-branch conditional or list trees programmatically inside plugins without static `if`/`elif` syntax.
- Forwarding slot mappings inside wrapper or headless component layers.
- Binding custom hyphenated or namespaced DOM events emitted by third-party JavaScript Web Components.
- Defining components in environments without importable `.py` source files (such as `exec()` harnesses or `.pyc`-only builds).

## Dynamic tags and direct `Element` construction

When a tag name is determined at runtime, construct an `ElementFactory` or call `create_element()` directly:

```python
from webcompy.elements import create_element
from webcompy.elements.types import Element
from webcompy.html import ElementFactory


def render_heading(level: int, text: str) -> Element:
    tag = f"h{min(max(level, 1), 6)}"
    factory = ElementFactory(tag)
    return factory(cls="dynamic-heading")[text]


def render_custom_node(tag_name: str, attrs: dict[str, str], label: str) -> Element:
    return create_element(tag_name, attrs, label)  # type: ignore[arg-type]
```

`ElementFactory(tag_name)` produces standard DSL-capable elements supporting immutable `[children]` derivation, rich `cls`/`style`, and keyword normalization. Direct `Element(tag_name, attrs=..., events=..., ref=..., children=...)` construction skips keyword normalization and is the lowest-level virtual node class.

## Explicit reactive control flow

`with reactive_view:` compiles directly down to `switch()`, `repeat()`, and `use_computed()`. You can invoke these primitives explicitly when constructing reactive nodes dynamically or outside `.py` source files:

### Conditional branching with `switch()`

```python
from webcompy.elements import switch
from webcompy.html import p
from webcompy.signal import use_computed, use_state

status = use_state(lambda: "loading")

view = switch(
    {"case": use_computed(lambda: status.value == "loading"), "generator": lambda: p["Loading..."]},
    {"case": use_computed(lambda: status.value == "ready"), "generator": lambda: p["Ready!"]},
    default=lambda: p["Idle"],
)
```

Each branch takes a `{"case": signal, "generator": lambda: ...}` mapping and an optional `default=` generator. Branch generators execute lazily only while active.

### Reactive collections with `repeat()`

`repeat()` exposes three typed overloads matching the underlying `RepeatElement`:

```python
from webcompy.elements import repeat
from webcompy.html import li, ul
from webcompy.signal import use_reactive_list

items = use_reactive_list(lambda: [{"id": 1, "text": "Alpha"}, {"id": 2, "text": "Beta"}])

list_view = ul[
    repeat(
        items,
        lambda item, _key: li[item["text"]],
        key=lambda item: item["id"],
    )
]
```

- **Keyed `ReactiveList`** (`key=fn`): `template` receives `(item, derived_key)` and reconciles DOM nodes by key.
- **Unkeyed `ReactiveList`** (`key=None`): `template` receives `(item,)` and rebuilds on change.
- **`ReactiveDict`** (no `key=` allowed): `template` receives `(value, dict_key)` and reconciles by dictionary key.

## Programmatic slot forwarding

Wrapper components (such as themed components wrapping headless primitives) often inspect `context.slots(name, fallback=lambda: None)` and forward a dynamic mapping using the reserved `slots=` keyword argument:

```python
from typing import Any

from webcompy.components import ComponentContext, define_component


@define_component()
def CardWrapper(context: ComponentContext[dict[str, Any]]):
    forwarded: dict[str, Any] = {}
    for name in ("header", "default", "footer"):
        content = context.slots(name, fallback=lambda: None)
        if content is not None:
            forwarded[name] = lambda c=content: c
    return InnerCard(context.props, slots=forwarded)
```

Application callers should still pass slots via `CardWrapper[slot("header")[...], ...]` rather than constructing `slots={...}` dictionaries manually (in the snippet above, `InnerCard` represents the wrapped component accepting `slots=`).

## Custom hyphenated and namespaced DOM events

On `webcompy.html` factories, `on_<event>=` uses the suffix verbatim without converting underscores to hyphens, and `attrs={...}` treats all keys as HTML attributes rather than event bindings. Standard HTML DOM events have no hyphens, so `on_click=`, `on_input=`, `on_keydown=`, and similar keywords cover standard elements.

When integrating third-party Web Components or libraries emitting custom events such as `sl-change` or `foo:bar`, attach the listener imperatively via `DomNodeRef` inside `@on_mounted`, or pass `events=` directly on `Element` / `event("sl-change")` on `create_element()`:

```python
from webcompy.elements import DOMEvent, create_element, event


def handle_change(ev: DOMEvent) -> None:
    print("Custom event received:", ev.type)


node = create_element("div", {event("sl-change"): handle_change}, "Listen here")
```

## Backward-compatibility syntax reference

WebComPy retains the earlier element construction APIs at runtime with no deprecation so existing applications continue running unmodified. Do not use these forms in new application code:

| Earlier syntax | Standard replacement |
|---|---|
| `from webcompy.elements import html` + `html.DIV({"class": "card"}, ...)` | `from webcompy.html import div` + `div(cls="card")[...]` |
| `html.BUTTON({"@click": fn}, "Save")` or `event("click")` | `button(on_click=fn)["Save"]` |
| `html.INPUT({":bind": sig, noderef: input_ref})` | `input_(bind=sig, ref=input_ref)` |
| `Card({"title": "A"}, slots={"header": lambda: h2["Hi"]})` | `Card(title="A")[slot("header")[h2["Hi"]]]` |
| `RouterLink(to="/docs", text=["Docs"])` | `RouterLink(to="/docs")["Docs"]` |
| `switch(...)` / `repeat(...)` for standard views | `with reactive_view:` (`if`/`elif`/`else`, comprehensions) |

Note that combining non-empty `text=` with subscript `[...]` children on `RouterLink` raises `WebComPyRouterException`.

## Next steps

- Return to standard element syntax in [Elements & Events](/documents/basic/elements-and-events) and [Reactive View](/documents/basic/reactive-view).
- Review component slot projection in [Components](/documents/basic/components).
- Explore extension hooks and headless wrappers in [Plugins](/documents/advanced/plugins) and [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [Elements, Routing & DI API](/documents/api/elements-and-routing).
