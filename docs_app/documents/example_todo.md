---
title: ToDo List
description: Reactive list filtering, empty states, rich cls/style dictionaries, slot() projection, and handle-mode reactive_view blocks in a browser ToDo app.
---

# ToDo List

This example builds a client-side ToDo application using `webcompy.elements` and `with reactive_view:`. Adding tasks, removing completed items, toggling checkboxes, switching between `All` / `Active` / `Done` filters, and rendering the empty state all update reactively without manual DOM syncing.

Use this pattern whenever a view manages a filterable collection of interactive items with per-row reactive state and named slots.

## What this demonstrates

- **Typed HTML DSL and named `slot()` projection**: `TodoPanel` exposes `"header"` and `"default"` slots consumed via `slot("header")[...]` inside `TodoPanel[...]` alongside lowercase tag factories from `webcompy.elements` (including `input_` for the reserved keyword collision).
- **Rich `style` and `cls` dictionaries**: `ToDoItem` toggles `style={"text_decoration": "line-through" if item["done"].value else None}` inside return-mode `with reactive_view:`, and the filter bar toggles `cls={"filter-btn": True, "active": filter_mode.value == ...}` reactively.
- **Handle-mode `with reactive_view() as list_view:`**: Only the list region swaps between `p(cls="empty-state")["No matching tasks."]` and the keyed comprehension `ul[[ToDoItem(item, key=item["id"]) for item in filtered.value]]`, keeping the panel chrome and input bar static.
- **Per-item nested signals and `DomNodeRef`**: Passing `checked=item["done"]` keeps checkbox state synchronized across filter switches, while `ref=input_ref` reads and clears the uncontrolled input on `"Add ToDo"`.
- **Isolated scoped CSS**: Styles declared on `TodoPanel.scoped_style`, `ToDoItem.scoped_style`, and `TodoApp.scoped_style` target only elements inside each component boundary. Because slotted children projected into `TodoPanel[...]` materialize in `TodoPanel`'s render scope, rules for the control bar, filter buttons, list container, and empty state live on `TodoPanel.scoped_style`.

## Key mechanisms and how to adapt

1. **Keyed filtering with `use_computed()`**: Deriving `filtered` with `use_computed(...)` and passing `key=item["id"]` preserves existing task DOM nodes when switching filters.
2. **Use `use_reactive_dict` for key-indexed maps**: Replace `use_reactive_list` with `use_reactive_dict(lambda: {...})` and iterate over `data.items()` when lookup or deletion by ID matters more than ordering.
3. **Upgrade inputs to validated fields**: Replace raw `DomNodeRef` inputs with `use_field()` and `use_form()` when adding validation messages or async submit states.

## Next steps

- See validated form inputs and accessible error wiring next in [Forms](/documents/examples/forms).
- Review reactive control flow and comprehensions in [Reactive View](/documents/basic/reactive-view), fine-grained signals in [Reactive State](/documents/basic/reactive-state), and element syntax in [Elements & Events](/documents/basic/elements-and-events).
- Follow the six-part guided tutorial starting at [Step 1: App Shell](/documents/guides/todo-app-shell).
