---
title: Elements & Events
description: Build reactive DOM trees in Python with webcompy.elements call-and-subscript factories, rich cls/style bindings, events, two-way bind, and DomNodeRef.
---

# Elements & Events

WebComPy lets you construct DOM trees directly in Python with `webcompy.elements`. Lowercase HTML tag factories use keyword arguments for attributes and subscript brackets for children (`tag(**attrs)[children]` or `tag[children]`), giving you static type checking, IDE autocomplete, immutable element reuse, and fine-grained reactive bindings.

Use `webcompy.elements` for all standard Python component views, pairing it with `with reactive_view:` whenever a view needs reactive conditionals or comprehensions.

## At a glance

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, button, div, span
from webcompy.signal import use_computed, use_state


@define_component()
def StepperControl(context: ComponentContext[None]):
    step = use_state(lambda: 1)

    def increment(_ev: DOMEvent) -> None:
        step.value += 1

    return div(cls="stepper")[
        span[use_computed(lambda: f"Step: {step.value}")],
        button(type="button", on_click=increment)["+1"],
    ]
```

## The `webcompy.elements` expression DSL

Import lowercase tag factories directly from `webcompy.elements` (or access them lazily through `from webcompy import elements` as `elements.div(...)`):

- **Two-stage immutable construction**: call `tag(**attrs)` to configure attributes, subscript `tag[children]` when no attributes are needed, or combine both as `tag(**attrs)[children]`. Reusing a configured base element creates independent copies without mutation:

```python
from webcompy.elements import span

pill = span(cls="pill")
alpha = pill["Alpha"]
beta = pill["Beta"]
```

  Subscripting an element that already has children raises `WebComPyException`.

- **Void elements**: HTML void tags (`area`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `param`, `source`, `track`, `wbr`) reject `[...]` with `WebComPyException`. Uncalled void factories placed directly inside `[...]` materialize as zero-attribute void tags (`div["Line 1", br, hr, "Line 2"]`).
- **Python keyword and builtin collision aliases**: tags colliding with Python keywords or builtins are exported as `del_`, `input_`, `map_`, and `object_` (listed in `webcompy.elements.__all__`). When accessed through the module namespace, `elements.input`, `elements.map`, and `elements.object` also exist as aliases (omitted from `__all__` so wildcard imports stay safe).
- **Child flattening and falsy filtering**: `[...]` accepts a single child or tuple of children and recursively flattens nested `list`, `tuple`, and generator iterables in document order. `None` and boolean `False` are omitted (supporting short-circuit `cond and el`), `int` and `float` convert to text nodes (preserving `"0"`), empty strings `""` are kept, and boolean `True` or unsupported object types raise `TypeError`.

## Attributes, rich `cls`, and inline `style`

Keyword attribute names map to HTML attributes using deterministic rules:

| Category | DSL example | Resulting HTML / behavior |
|---|---|---|
| Class attribute | `cls="btn"` or `class_="btn"` | `class="btn"` (`cls` is recommended; passing both raises `TypeError`). |
| Reserved & hyphenated | `for_="email"`, `aria_label="Close"`, `data_test_id="ok"` | `for="email"`, `aria-label="Close"`, `data-test-id="ok"` (strips one trailing `_`, converts remaining `_` to `-`). |
| Rich `cls` sequence | `cls=["card", None, False, "", "card"]` | Deduplicated `class="card"`; reactive when any item is a `SignalBase[str]`. |
| Rich `cls` mapping | `cls={"btn": True, "is-active": active}` | Toggles tokens reactively when values are `SignalBase[bool]`. |
| Inline `style` mapping | `style={"margin_top": 0, "--accent": color, "display": mode}` | Underscores become hyphens, leading `--` stays intact, `0` serializes, and `None`/`False`/`""` omit the declaration (`True` raises `TypeError`). |
| Escape hatch | `attrs={"xml:lang": "en"}` | Merges keys verbatim; colliding effective attribute names raise `TypeError`. |

Static `cls` and `style` inputs fold once with zero reactive subscriptions. Inputs containing a `SignalBase` update the DOM attribute reactively through an element-owned computed. Boolean HTML attributes (such as `disabled=True`) emit a valueless attribute when `True` and omit it when `False` or `None`.

## Events, two-way `bind`, refs, and keys

Directive keywords integrate DOM interactions without dictionary keys:

- **`on_<event>=callable`**: attaches a DOM event listener (`on_click`, `on_input`, `on_submit`, `on_keydown`, etc.). Handlers receive a `DOMEvent` (`ev.target`, `ev.preventDefault()`, `ev.stopPropagation()`) and may be sync or `async def` functions (uncaught async errors route to the nearest `ErrorBoundary`). Non-callable values raise `TypeError`.
- **`bind=signal`**: wires two-way binding onto form controls (`input_`, `textarea`, `select`, checkboxes, radios) following the framework's bind validation contract.
- **`ref=node_ref`**: captures the mounted DOM node into a `DomNodeRef` (`TypeError` for non-`DomNodeRef`). Access `node_ref.focus()`, `node_ref.element`, or `await node_ref.get_bounding_client_rect()` (`BoundingClientRect`) inside `@on_mounted` or event handlers. Subscripting a `ref=` base element more than once raises `WebComPyException`.
- **`preserve_children=bool`**: preserves externally managed child DOM nodes during hydration (`TypeError` for non-`bool`).
- **`key=str | int`**: attaches reconciliation metadata for list items inside `with reactive_view:` without emitting a `key` attribute into the DOM.

```python
from webcompy.components import ComponentContext, define_component, on_mounted
from webcompy.elements import DOMEvent, DomNodeRef, button, form, input_
from webcompy.signal import use_state


@define_component()
def QuickSearch(context: ComponentContext[None]):
    query = use_state(lambda: "")
    input_ref = DomNodeRef()

    @on_mounted
    def focus_input() -> None:
        input_ref.focus()

    def handle_submit(ev: DOMEvent) -> None:
        ev.preventDefault()
        print("Searching for:", query.value)

    return form(on_submit=handle_submit)[
        input_(type="search", ref=input_ref, bind=query, placeholder="Search..."),
        button(type="submit")["Go"],
    ]
```

## Specialized element helpers

- `raw_html(html_str_or_signal, wrapper="span")` injects trusted raw HTML inside a wrapper tag — never pass untrusted user input.
- `text(val, enable_multiline=True)` renders multiline text nodes separated by `<br>` elements.
- Returning a `list` or `tuple` directly from a component renders multiple sibling root nodes with no extra wrapper tag.

## Choosing a view style

| Approach | Best for | Key characteristics |
|---|---|---|
| **`webcompy.elements` + `with reactive_view:`** *(default)* | All standard Python components and interactive views | Static typing and IDE completion, immutable element composition, reactive `if`/`elif`/`else`, comprehensions, and f-strings in standard Python syntax. |
| **`render_template()`** | HTML-first markup or Jinja2 migrations | Compile-time parsed HTML strings with `{{ }}` interpolation, filters, and template directives. |
| **Programmatic & raw primitives (`webcompy.elements.raw`)** | Plugins, headless wrappers, dynamic tags, custom events, non-`.py` environments | Direct `ElementFactory(tag)`, `Element`, `raw.DIV(...)`, `raw.create_element()`, `raw.event()`, `raw.noderef`, `raw.break_line()`, `switch()`, and `repeat()`. See [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements). |

## Notes & caveats

- Always call `DomNodeRef` methods inside `@on_mounted` or event handlers, not during initial setup before the DOM element exists.
- Prefer keyed comprehensions inside `with reactive_view:` for interactive lists so element state and focus follow the right item across reorders.
- Re-deriving a base element built with `bind=`, rich `cls`, or rich `style` creates fresh framework-owned reactive state for each clone so unmounted intermediates leave zero signal edges.

## Next steps

- Write reactive conditionals, comprehensions, and derived expressions in [Reactive View](/documents/basic/reactive-view).
- Render Markdown files into element trees in [Markdown Documents](/documents/basic/markdown-documents).
- Compare Python element trees with HTML strings in [HTML Templates](/documents/basic/template-html).
- Use `bind=` with validated form controls in [Forms](/documents/basic/forms).
- Explore low-level dict-based element builders in `webcompy.elements.raw`, explicit `switch()`/`repeat()`, and custom hyphenated DOM events in [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements).
- Full API: [Elements, Routing & DI API](/documents/api/elements-and-routing).
