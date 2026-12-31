---
title: Overlay Components
description: Accessible Modal, Drawer, Dropdown, Toast, Tooltip, and Popover overlays with keyboard and focus management.
---

# Overlay Components

WebComPy ships accessible overlay primitives — `Modal`, `Drawer`, `Dropdown`, `ToastHost` (paired with `use_toast()`), `Tooltip`, and `Popover` — rendered through `Teleport` and animated with `Transition`. Every overlay component ships as a headless/themed pair following the model described in [UI Primitives](/documents/ui/primitives).

## At a glance

Control overlay visibility with reactive `Signal[bool]` state and close callbacks:

```python
from webcompy import use_state
from webcompy.elements import p, slot
from webcompy.ui import Modal

open_modal = use_state(lambda: False)

Modal(
    open=open_modal,
    on_close=lambda: setattr(open_modal, "value", False),
    aria_label="Confirm action",
)[slot(lambda: p["Modal body content."])]
```

## Component overview

| Component | Purpose | Key props | Headless / Themed |
|---|---|---|---|
| `Modal` | Centered dialog with backdrop, focus trap, and Escape/backdrop dismiss | `open`, `on_close`, `aria_label`, `aria_labelledby`, `close_on_backdrop`, `close_on_escape` | `webcompy.ui.headless.Modal` / `webcompy.ui.Modal` |
| `Drawer` | Slide-in panel anchored to a viewport edge | `open`, `on_close`, `edge` (`left`\|`right`\|`top`\|`bottom`), `aria_label`, `close_on_backdrop`, `close_on_escape` | `webcompy.ui.headless.Drawer` / `webcompy.ui.Drawer` |
| `Dropdown` | Triggered menu (`role="menuitem"`) with keyboard arrow navigation | `open`, `on_close`, `align`, `positioning`, `render_closed`, slots: `trigger`, `default` | `webcompy.ui.headless.Dropdown` / `webcompy.ui.Dropdown` |
| `ToastHost` | Teleported live-region queue driven by `use_toast()` | `toasts`, `on_dismiss`, `on_remove`, `transition_name` | `webcompy.ui.headless.ToastHost` / `webcompy.ui.ToastHost` |
| `Tooltip` | Non-modal hint shown on hover or focus | `content`, `open`, `on_open_change`, `placement` (`top`\|`bottom`\|`left`\|`right`), `disabled`, slots: `trigger`, `default` | `webcompy.ui.headless.Tooltip` / `webcompy.ui.Tooltip` |
| `Popover` | Click-toggled non-modal dialog panel | `open`, `on_close`, `on_open_change`, `aria_label`, `placement`, slots: `trigger`, `default` | `webcompy.ui.headless.Popover` / `webcompy.ui.Popover` |

## Modal

`Modal` implements the dialog accessibility contract: `role="dialog"`, `aria-modal`, focus trap, Escape to close, optional backdrop click, and focus return when dismissed.

## Drawer

`Drawer` shares the modal focus-trap and keyboard contract with an `edge` prop (`left` | `right` | `top` | `bottom`) controlling which side of the viewport slides open.

## Dropdown

`Dropdown` uses named slots: `trigger` for the toggle label/button content and `default` for `role="menuitem"` items. Built-in keyboard handling supports ArrowDown/ArrowUp with wrapping, Home/End, Escape, and Enter/Space.

## Toast

`use_toast()` (from `webcompy.ui.composables`) returns `(push, toast_state)` where `push(message, variant, duration)` enqueues a notification with auto-dismiss duration in seconds. `ToastHost` renders the active queue in a Teleported live region:

```python
from webcompy.ui import ToastHost
from webcompy.ui.composables import use_toast

push, toast_state = use_toast()
push("Saved!", "success", 3.0)
ToastHost(toasts=toast_state.toasts, on_dismiss=toast_state.dismiss, on_remove=toast_state._remove)
```

## Tooltip

`Tooltip` opens on hover or focus, closes on leave, blur, or Escape, and anchors its `content` to the trigger slot by default; set `placement` to `top`, `bottom`, `left`, or `right` and `disabled=True` to suppress it entirely. Give the trigger focusable content (or plain text, which receives `tabindex="0"`) so keyboard users can reach the hint, and re-create the component from `with reactive_view:` branches when `placement` must change reactively.

## Popover

`Popover` toggles a non-modal `role="dialog"` panel from its `trigger` slot button: a second trigger click, an outside click, or Escape closes the panel and returns focus to the trigger. Supply the panel through the default slot with a lazy `slot(lambda: ...)` callable like the other overlays, and drive or observe visibility with `open`, `on_close`, or `on_open_change`.

## Live example

Use the buttons and menu trigger below to test live `Modal`, `Drawer`, `Dropdown`, and `ToastHost` instances rendered on this page. Hover or focus the tooltip trigger, switch its placement with the Top/Bottom/Left/Right buttons, and open the `Popover` to click its counter button while dismissing it with an outside click or Escape.

## Notes & caveats

- Always supply either `aria_label` or `aria_labelledby` on `Modal` and `Drawer` so screen readers announce the dialog's accessible name.
- Place `ToastHost` once at a layout or page level outside scrolling containers.
- Keep tooltip triggers focusable and hint text short; disabled tooltips never open on hover or focus.
- Pass overlay panel content through lazy `slot(lambda: ...)` callables so reopened panels always render fresh interactive content.

## Next steps

- Review the two-layer architecture and part class hooks in [UI Primitives](/documents/ui/primitives).
- Explore tabs, accordions, alerts, progress bars, badges, skeletons, cards, and feedback ratings in [Disclosure & Feedback](/documents/ui/disclosure).
- Learn how `@layer components` and theme tokens work in [Styling & Themes](/documents/basic/styling-and-themes).
- Inspect headless `data-state` attributes, part-class props, and custom theme authoring in [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
