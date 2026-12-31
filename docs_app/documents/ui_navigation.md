---
title: Navigation
description: Navigate pages and hierarchies with Breadcrumb, Pagination, Stepper, and TreeView.
---

# Navigation

Navigation components from `webcompy.ui` cover page trails, paged lists, multi-step flows, and hierarchical trees. Each ships as a headless behavior core with a token-themed skin of the same name.

## Component overview

| Component | Purpose | Key props |
|---|---|---|
| `Breadcrumb` | Semantic trail showing the current location in a hierarchy | `items` (`label`/`href` entries), `on_navigate`, `separator` |
| `Pagination` | Bounded page controls with ellipsis collapsing | `page`, `total_pages`, `sibling_count`, `on_page_change` |
| `Stepper` | Ordered step progress for multi-step flows | `steps` (`label`/`description` entries), `active`, `on_step_click` |
| `TreeView` | Expandable hierarchy with roving focus and keyboard navigation | `items` (nested nodes), `selected`, `expanded`, `on_select`, `on_expand_change` |

## Live example

Interact with the live `Breadcrumb`, `Pagination`, `Stepper`, and `TreeView` examples below. Click breadcrumb items, page through the item list, step forward and back or click a step, and expand tree branches by mouse or keyboard.

## Notes & caveats

- `Breadcrumb` renders the final item as the current page (`aria-current="page"`, not a link) and only fires `on_navigate` for non-final items with safe hrefs; unsafe hrefs render as plain text.
- `Pagination` clamps `page` into range, disables the prev/next buttons at the boundaries, and collapses long ranges with ellipses based on `sibling_count`.
- `Stepper` derives each step's `completed`/`active`/`upcoming` state from `active` unless a step sets `state` explicitly; clickable steps require `on_step_click`.
- `TreeView` has built-in keyboard support: Arrow keys move and expand/collapse, Home/End jump to the ends, and Enter or Space selects. Bind `selected` and `expanded` to signals to control them from your app.

## Next steps

- Display, edit, and summarize records in [Data Display & Editor](/documents/ui/data).
- Explore form controls in [Inputs](/documents/ui/inputs).
- Inspect `data-state` contracts and styling hooks in the [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
