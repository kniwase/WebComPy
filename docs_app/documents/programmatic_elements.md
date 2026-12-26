---
title: Programmatic & Low-Level Elements
description: Build dynamic element trees with webcompy.elements.raw, explicit reactive control flow, custom DOM event bindings, and programmatic slot forwarding for plugins, libraries, and non-.py environments.
---

# Programmatic & Low-Level Elements

Standard WebComPy applications author views with lowercase HTML tag factories and `slot()` from `webcompy.elements`, paired with `with reactive_view:`. This Advanced guide covers the lower-level dictionary-based APIs in `webcompy.elements.raw` and the explicit control-flow primitives underneath that syntax for plugin authors, headless UI library builders, metaprogramming code, non-`.py` execution environments, and framework contributors.

## When to use `webcompy.elements.raw` and low-level primitives

Use these APIs when declarative Python view syntax cannot express the structure directly:

- Generating HTML tags or attribute dictionaries dynamically from runtime configuration or CMS schemas.
- Building N-branch conditional or list trees programmatically inside plugins without static `if`/`elif` syntax.
- Forwarding slot mappings inside wrapper or headless component layers.
- Binding custom hyphenated or namespaced DOM events emitted by third-party JavaScript Web Components.
- Defining components in environments without importable `.py` source files (such as `exec()` harnesses or `.pyc`-only builds).

## Dictionary-based construction with `webcompy.elements.raw`

`webcompy.elements.raw` is loaded lazily on demand and exposes uppercase dict-based tag factories (`A`..`WBR`, `BR`), `TEXT`, `create_element`, `event`, `noderef`, and `break_line`. Access it via `from webcompy.elements.raw import ...` or `from webcompy.elements import raw`.

```python
from webcompy.elements import DomNodeRef, ElementFactory
from webcompy.elements.raw import DIV, INPUT, break_line, create_element, event, noderef
from webcompy.elements.types import Element
from webcompy.signal import use_state


def render_heading(level: int, label: str) -> Element:
    tag = f"h{min(max(level, 1), 6)}"
    factory = ElementFactory(tag)
    return factory(cls="dynamic-heading")[label]


def render_dynamic_card(tag_name: str, attrs: dict[str, str], label: str) -> Element:
    return create_element(tag_name, attrs, label)  # type: ignore[arg-type]


def render_raw_field() -> Element:
    value = use_state(lambda: "")
    input_ref = DomNodeRef()
    return DIV(
        {"class": "field"},
        INPUT({"type": "text", ":bind": value, noderef: input_ref, event("input"): lambda _ev: None}),
        break_line(),
    )
```

`ElementFactory(tag_name)` produces DSL-capable elements supporting immutable `[children]` derivation, rich `cls`/`style`, and keyword normalization. Calling `raw.DIV(...)`, `raw.create_element(...)`, or `Element(tag_name, attrs=..., events=..., ref=..., children=...)` directly skips keyword normalization and accepts arbitrary attribute dictionaries alongside `raw.event(...)` and `raw.noderef`.

## Explicit reactive control flow

`with reactive_view:` compiles directly down to `switch()`, `repeat()`, and `use_computed()`. You can invoke these primitives explicitly when constructing reactive nodes dynamically or outside `.py` source files:

### Conditional branching with `switch()`

```python
from webcompy.elements import p, switch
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
from webcompy.elements import li, repeat, ul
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

On `webcompy.elements` lowercase tag factories, `on_<event>=` uses the suffix verbatim without converting underscores to hyphens, and `attrs={...}` treats all keys as HTML attributes rather than event bindings. Standard HTML DOM events have no hyphens, so `on_click=`, `on_input=`, `on_keydown=`, and similar keywords cover standard elements.

When integrating third-party Web Components or libraries emitting custom events such as `sl-change` or `foo:bar`, attach the listener imperatively via `DomNodeRef` inside `@on_mounted`, or pass `event("sl-change")` from `webcompy.elements.raw` to `raw.DIV(...)` or `raw.create_element(...)`:

```python
from webcompy.elements import DOMEvent
from webcompy.elements.raw import DIV, create_element, event


def handle_change(ev: DOMEvent) -> None:
    print("Custom event received:", ev.type)


from_factory = DIV({event("sl-change"): handle_change}, "Listen here")
from_helper = create_element("div", {event("sl-change"): handle_change}, "Listen here")
```

## Next steps

- Return to standard element syntax in [Elements & Events](/documents/basic/elements-and-events) and [Reactive View](/documents/basic/reactive-view).
- Review component slot projection in [Components](/documents/basic/components).
- Explore extension hooks and headless wrappers in [Plugins](/documents/advanced/plugins) and [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [Elements, Routing & DI API](/documents/api/elements-and-routing).
