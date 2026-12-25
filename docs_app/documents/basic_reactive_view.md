---
title: Reactive View
description: Write reactive conditionals, list and dict comprehensions, and derived text or attributes using standard Python syntax inside with reactive_view: blocks and @reactive_view helpers.
---

# Reactive View

`reactive_view` lets you write reactive conditionals (`if`/`elif`/`else`), list comprehensions, `ReactiveDict.items()` comprehensions, and derived f-strings or attributes using standard Python syntax inside a scoped block. At decoration time, WebComPy compiles only the `with reactive_view:` block into fine-grained reactive nodes while leaving all setup code outside the block run-once and untouched.

Use `with reactive_view:` (or `@reactive_view` on standalone view helpers) whenever a component view contains branching, filtered lists, or derived expressions and you want standard Python readability with full `pyright` and `ruff` checking.

## At a glance

Always import `reactive_view` from its own submodule `webcompy.reactive_view` (it is not re-exported from `webcompy` or `webcompy.html`), and import HTML tag factories and `slot` from `webcompy.html`:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent
from webcompy.html import button, div, h2, li, p, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_reactive_list, use_state


@define_component()
def TaskSummary(context: ComponentContext[None]):
    items = use_reactive_list(lambda: [{"id": 1, "title": "Read docs"}, {"id": 2, "title": "Ship app"}])
    filter_text = use_state(lambda: "")

    def add_item(_ev: DOMEvent) -> None:
        next_id = len(items.value) + 1
        items.append({"id": next_id, "title": f"Task {next_id}"})

    with reactive_view:
        return div(cls="summary")[
            h2[f"Tasks ({len(items.value)})"],
            button(type="button", on_click=add_item)["Add"],
            p["No matching tasks."]
            if not items.value
            else ul[
                [
                    li(key=item["id"])[span[item["title"]]]
                    for item in items
                    if filter_text.value.lower() in item["title"].lower()
                ]
            ],
        ]
```

Statements above `with reactive_view:` run once on mount just like any other component setup code. Functions that do not reference `reactive_view` bypass source lookup and AST parsing entirely (zero-parse fast path).

## Return-mode blocks (`with reactive_view:`)

Use `with reactive_view:` as the final statement of a `@define_component()` setup function (it may follow `await` statements in `async def` setup functions) to make the returned view reactive:

- **Conditionals**: `if`/`elif`/`else` blocks and ternary expressions (`a if cond else b`) swap DOM branches reactively when the condition reads one or more signals, rendering nothing when the active branch yields `None` (including early-return `if` followed by `return None`). Conditions that read zero signals evaluate statically with no reactive subscription.
- **Fine-grained text and attributes**: non-literal child expressions and attribute values — such as `f"Length: {len(draft.value)}"`, `disabled=not draft.value`, or dynamic values inside `cls={...}` and `style={...}` dictionaries — track signal reads on initial evaluation. Expressions reading signals bind an element-owned computed that updates only that text node or attribute; zero-signal expressions pass their static value directly.
- **Single-evaluation probing**: element, component, and `slot()` calls run once (only their arguments are classified). Probed child and attribute expressions evaluate once initially to seed any reactive binding, then once per dependency change. If a probed child expression returns an `Element`, it mounts once as a static node.
- **Preserved non-evaluated arguments**: constant literals and arguments passed to `on_<event>`, `bind`, `ref`, `preserve_children`, `key`, component props, and `slot()` generators are never wrapped in reactive thunks, and `lambda` bodies stay untransformed. Component props therefore receive raw signal objects (e.g., `Badge(count=count)`) or plain one-time values (e.g., `Badge(label=f"{name.value}")`).

## Scoped partial subviews (`with reactive_view() as handle:`)

When only one region of a larger static layout needs reactive control flow, use handle mode to bind a single-use slot node and assign its value with `handle.set(...)`:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.html import h1, p, section
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_state


@define_component()
def StatusLayout(context: ComponentContext[None]):
    mode = use_state(lambda: "loading")

    with reactive_view() as banner:
        if mode.value == "loading":
            banner.set(p["Loading..."])
        elif mode.value == "error":
            banner.set(p["Something went wrong."])
        else:
            banner.set(p["Ready!"])

    return section[
        h1["Dashboard"],
        banner,
    ]
```

- `handle.set(...)` accepts any single value valid inside `[...]` (elements, strings, numbers, signals, or `None` to render nothing) and wraps a `list` or `tuple` in one fragment.
- Embedding the same `handle` in more than one position (for example `div[banner, banner]`) raises `WebComPyComponentException`.

## Standalone view helpers (`@reactive_view`)

Outside `@define_component()`, apply `@reactive_view` to a helper function to transform either its `with reactive_view:` blocks or its pure return body when no block is present:

```python
from webcompy.html import span
from webcompy.reactive_view import reactive_view
from webcompy.signal import SignalBase


@reactive_view
def status_badge(active: SignalBase[bool]):
    return span(cls={"badge": True, "is-active": active.value})["On" if active.value else "Off"]
```

Decorated functions preserve their original closures, positional and keyword-only defaults, annotations, `__name__`, `__qualname__`, and `__module__`, and resolve module globals live without adding names to the module namespace.

## Reactive comprehensions

List comprehensions inside `with reactive_view:` map to three reactive forms depending on their shape:

| Comprehension form | Example | Runtime behavior |
|---|---|---|
| **Unfiltered single-clause list** | `[li(key=t["id"])[t["title"]] for t in todos]` | Binds directly to the reactive list with `key=` promoted for DOM node reuse; per-item event closures isolate each iteration's variable without late-binding aliasing. |
| **Filtered, multi-clause, or reactive-read sequence** | `[li(key=t["id"])[t["title"]] for t in todos if not hide_done.value or not t["done"].value]` or `[li[x] for x in items.value]` | Tracks reads across both the sequence expression and filter predicates, reconciling through a computed list while preserving matching keyed DOM nodes. |
| **Unfiltered `ReactiveDict.items()`** | `[span[f"{k}: {v.value}"] for k, v in records.items()]` | Reconciles insertions and deletions directly by dictionary key when `key=` is omitted or equals `k`; filtered or re-keyed dict comprehensions fall back to a computed list. |

- When the root of a comprehension body is a component call with `key=`, WebComPy promotes `key` to list reconciliation and strips `key` from the component's `props` dictionary.
- Comprehensions whose iterable reads zero signals (such as `range(3)`) expand statically with zero signal subscriptions.

## Decoration-time grammar and constraints

`@define_component()` and `@reactive_view` validate every `with reactive_view` block at decoration time and raise `WebComPyComponentException` citing the offending construct, source filename, and line number:

- **Allowed statements**: `if`/`elif`/`else`, single-name assignment (`x = expr`), `pass`, and `return expr` (return mode) or `h.set(expr)` (handle mode).
- **Disallowed constructs outside `lambda` bodies**: imperative `for`/`while` loops, attribute/subscript mutations (`state.value = 1`), `def`/`class`/`with`/`try`, walrus operator (`:=`), `await`, `yield`, async comprehensions, nested `with reactive_view` blocks, and reassigning the handle variable (`h = ...`).
- **`lambda` exemption**: event handler and slot generator `lambda` bodies are untouched, so `on_click=lambda ev: items.append(item)` works as standard Python.
- **Every-path completeness**: in return mode the block must be the final statement of the function and every control-flow path must terminate in exactly one `return`; in handle mode every path must call `h.set(...)` exactly once.
- **Importable `.py` source required**: because transformation reads function source at decoration time, components using `with reactive_view:` cannot be defined in interactive REPL sessions, `exec()` strings, or `.pyc`-only distributions without source files. Missing source raises `WebComPyComponentException` naming the function and explaining this requirement.
- **Untransformed execution guard**: entering `with reactive_view:` or `with reactive_view() as h:` inside a plain undecorated function raises `WebComPyComponentException`.

## Notes & caveats

- Always import `reactive_view` from `webcompy.reactive_view`; neither `webcompy` nor `webcompy.html` re-exports it.
- Keep state creation (`use_state`, `use_reactive_list`, `use_reactive_dict`), lifecycle hooks, DI calls, and `await` statements above the `with reactive_view:` block.
- For dynamically generated N-branch trees, plugin hooks, or non-`.py` environments where decoration-time AST rewriting does not apply, use the low-level primitives documented in [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements).

## Next steps

- Review element factories, attributes, rich `cls`/`style`, events, and `bind=` in [Elements & Events](/documents/basic/elements-and-events).
- Explore a live interactive app using `with reactive_view() as list_view:`, `slot()`, rich `cls`/`style`, and keyed filtered comprehensions in [ToDo List](/documents/examples/todo).
- Compare Python views with HTML string markup in [HTML Templates](/documents/basic/template-html).
- Use low-level dynamic element builders in [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements).
- Full API: [Elements, Routing & DI API](/documents/api/elements-and-routing).
