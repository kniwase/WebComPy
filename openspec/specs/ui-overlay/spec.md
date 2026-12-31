# UI Overlay Components Specification

## Purpose

First-party overlay components — Modal, Drawer, Dropdown, and Toast — as headless/themed pairs built on the Teleport, Transition, and UI primitives foundations. The headless layer owns behavior, ARIA, keyboard interaction, focus management, and trigger anchoring; the themed layer composes it with token-based defaults delivered through the primitives stylesheet. Overlay state (open/close, toast queue) follows the reactive contracts, overlay content renders at the document root through Teleport with Transition-driven open/close animation, and dropdown menus anchor to their trigger by default.

## Requirements

### Requirement: Modal shall implement the dialog accessibility contract [REQ-UIOVERLAY-001]

- **Boundary**: `end-user`

While open, headless Modal SHALL render through Teleport to `body` in a Transition as `role="dialog"`, `aria-modal="true"`, and `data-state="open"`, named by `aria-label` or `aria-labelledby`. Focus SHALL move in on open, cycle among focusable descendants queried at trap time (the panel itself if none), and return on close to the pre-open element if still connected.

#### Scenario: [EndUser] Focus is trapped while open

- **WHEN** a Modal is open and the user presses Tab on the last focusable element inside it
- **THEN** focus SHALL move to the first focusable element inside the Modal
- **AND** focus SHALL never reach content behind the Modal while it is open

#### Scenario: [EndUser] Focus returns to the trigger on close

- **WHEN** a button opens a Modal and the Modal is subsequently closed
- **THEN** focus SHALL return to that button

### Requirement: Modal shall support Escape and backdrop dismissal through the open/close contract [REQ-UIOVERLAY-002]

- **Boundary**: `api`

Modal SHALL accept reactive `open` and `on_close`. Escape and backdrop click SHALL each invoke `on_close`, each disable-able by prop (`close_on_escape`, `close_on_backdrop`; both default enabled). Document dismissal listeners SHALL register on open and be removed on close or unmount.

#### Scenario: [API] Escape closes the modal

- **WHEN** a Modal is open and the user presses Escape
- **THEN** the `on_close` callback SHALL be invoked
- **AND** after closing, the Escape listener SHALL be removed from the document

### Requirement: Drawer shall provide an edge panel with the modal accessibility contract [REQ-UIOVERLAY-003]

- **Boundary**: `end-user`

Headless Drawer SHALL render through Teleport + Transition a panel at `edge` (`left`, `right`, `top`, or `bottom`; default `right`; reflected as `data-edge`) under the Modal accessibility contract. Themed Drawer SHALL apply a tokenized surface (`--color-bg-elevated`, `--color-fg`, border, `--shadow-lg`), padding, and Modal's backdrop scrim.

#### Scenario: [EndUser] Drawer from the right edge

- **WHEN** a Drawer configured for the right edge opens
- **THEN** the panel SHALL render at the right edge of the viewport via Teleport
- **AND** focus SHALL move into the panel and be trapped as with Modal
- **AND** its padding SHALL be `var(--space-5)` and its panel colors SHALL meet WCAG 2.1 AA contrast in both light and dark themes

### Requirement: Dropdown shall implement the menu button pattern [REQ-UIOVERLAY-004]

- **Boundary**: `end-user`

Trigger SHALL expose `aria-expanded`, `aria-haspopup="menu"`, `aria-controls` referencing `role="menu"` (no list markers, `role="menuitem"`, Teleport + Transition), toggle on click, stop propagation, and use `trigger`/`default` slots (not `items`). Keys (enabled items, identity/equality): closed-trigger `ArrowDown`/`ArrowUp` open and focus edges (`tabindex="-1"` on non-native items); Arrow wrap, Home/End jump, Escape close + refocus, Enter/Space activate + close.

#### Scenario: [EndUser] Arrow key navigation

- **WHEN** a Dropdown is open with three items and focus is on the first item
- **THEN** ArrowDown SHALL move focus to the second item, and ArrowDown from the last item SHALL wrap to the first
- **AND** trigger and menu SHALL carry `data-state="open"` while open

#### Scenario: [EndUser] Closed trigger ArrowDown and ArrowUp open and focus edge items

- **WHEN** a closed signal-controlled Dropdown trigger receives `ArrowDown` or `ArrowUp`
- **THEN** the menu SHALL open, the focused non-natively-focusable menu item SHALL receive `tabindex="-1"`, and focus SHALL move to the first enabled item for `ArrowDown` or the last enabled item for `ArrowUp`

#### Scenario: [EndUser] Proxy-equal active element advances menu focus

- **WHEN** the active element is a distinct wrapper object equal to the first enabled menu item and `ArrowDown` is pressed
- **THEN** focus SHALL advance to the second enabled menu item

#### Scenario: [EndUser] Escape returns focus to the trigger

- **WHEN** a Dropdown is open and the user presses Escape
- **THEN** the menu SHALL close and focus SHALL return to the trigger button

#### Scenario: [EndUser] Trigger activation does not reach document listeners

- **WHEN** the application registers a document-level click listener and the user clicks the trigger of a closed Dropdown
- **THEN** the menu SHALL open and stay open (the click SHALL NOT propagate to document listeners that would close it)

### Requirement: Dropdown shall close on outside interaction without toggle races [REQ-UIOVERLAY-005]

- **Boundary**: `end-user`

A capture-phase document click listener SHALL close an open Dropdown on outside click, excluding its trigger and menu, registered on open and removed on close or unmount. Capture ordering SHALL close an open menu when a sibling trigger activates, while a click on its own trigger SHALL toggle exactly once.

#### Scenario: [EndUser] Outside click closes the menu

- **WHEN** a Dropdown is open and the user clicks an element that is neither the trigger nor inside the menu
- **THEN** the menu SHALL close

#### Scenario: [EndUser] Trigger click toggles without race

- **WHEN** a Dropdown is open and the user clicks the trigger
- **THEN** the menu SHALL close exactly once (toggle), not close-and-reopen

#### Scenario: [EndUser] Activating a sibling dropdown closes the open menu

- **WHEN** two Dropdowns are rendered and one is open, and the user clicks the other Dropdown's trigger
- **THEN** the open menu SHALL close and the clicked trigger's menu SHALL open

### Requirement: Toast shall provide an imperative queue rendered in a live region [REQ-UIOVERLAY-006]

- **Boundary**: `api`

`use_toast()` SHALL return `(push, state)` — `push(message, variant, duration)` (seconds, `float | None`; `None` disables auto-dismiss) appends to `toasts`, state `dismiss`. Host SHALL Teleport-render queue in `aria-live="polite"` region (error `role="alert"`, else `role="status"`); each toast SHALL expose `data-state="visible"`, flex layout, and a dismiss button (`aria-label="Dismiss"`, text `"\u00d7"`), marked `hidden` on dismiss before leave-end removal.

#### Scenario: [API] Push and render

- **WHEN** a component calls the push function with the message "Saved"
- **THEN** a toast with that message SHALL appear in the host's live region with a dismiss button whose text content equals `"\u00d7"`
- **AND** screen-reader announcements SHALL follow the live region's politeness

### Requirement: Toast auto-dismiss timers shall be tracked and cleaned up [REQ-UIOVERLAY-007]

- **Boundary**: `api`

Each toast SHALL auto-dismiss after its duration elapses (seconds, default `3.0`; `None` never auto-dismisses); dismissal SHALL mark `hidden` and run leave handling before removal. Timers SHALL be cancelled on manual dismiss, on auto-dismiss, and on component destruction, and SHALL NOT fire after their toast is removed or their component is destroyed.

#### Scenario: [API] Auto-dismiss after duration

- **WHEN** a toast is pushed with a 2-second duration
- **THEN** the toast SHALL be dismissed once the duration elapses

#### Scenario: [API] Timers do not outlive the component

- **WHEN** a component with pending toast timers is destroyed
- **THEN** all pending timers SHALL be cancelled and SHALL NOT dismiss or error afterwards

### Requirement: Overlay components shall generate per-instance, hydration-stable DOM ids [REQ-UIOVERLAY-008]

- **Boundary**: `end-user`

Generated ids for Modal, Drawer, and Dropdown elements (panel, backdrop, trigger, menu) SHALL derive from the instance hydration-stable transfer id, sanitized for `id` use, not from a name-only hash. Ids SHALL be unique among rendered instances and identical in SSR and hydrated tree, so `aria-controls`, outside-click, focus return, and Escape target the correct instance.

#### Scenario: [EndUser] Two dropdowns on one page have distinct ids

- **WHEN** a page renders two Dropdown components at the same time
- **THEN** their trigger and menu elements SHALL have different `id` attribute values
- **AND** each trigger's `aria-controls` SHALL reference its own menu

### Requirement: Dropdown shall support a static render mode for SSR-visible menus [REQ-UIOVERLAY-009]

- **Boundary**: `api`

`render_closed` (default `False`) SHALL, when enabled, keep the Dropdown menu in the DOM through Teleport while closed, hidden via the boolean `hidden` attribute instead of conditional rendering and without enter/leave animation. Menu items SHALL then appear in server-rendered HTML, and `aria-controls` SHALL reference an in-DOM menu at all times.

#### Scenario: [API] Closed menu content is present in server-rendered output

- **WHEN** a page server-renders a Dropdown with `render_closed` enabled and the menu closed
- **THEN** the menu's item links SHALL be present in the SSR HTML (inside the Teleport block, hidden)
- **AND** after hydration the menu element SHALL remain in the DOM and hidden

### Requirement: Dropdown menus shall be anchored to their trigger by default [REQ-UIOVERLAY-010]

- **Boundary**: `end-user`

While open, Dropdown SHALL measure the trigger rect and style the teleported menu at its bottom edge, horizontally at start (`align="start"`, default) or end (`align="end"`), re-measuring on scroll/resize (listeners removed on close/unmount). Themed default SHALL be `positioning="anchor"`; `positioning="none"`, SSR, and closed states SHALL emit no anchor styles.

#### Scenario: [EndUser] Menu opens below the trigger

- **WHEN** a Dropdown menu opens
- **THEN** the menu's top edge SHALL align with the trigger's bottom edge and its horizontal anchor SHALL match the configured alignment

#### Scenario: [EndUser] Anchoring follows scroll and resize

- **WHEN** a Dropdown is open and the page is scrolled or the window is resized
- **THEN** the menu SHALL re-anchor to the trigger's current position

#### Scenario: [EndUser] Consumer-controlled positioning

- **WHEN** a themed Dropdown is created with `positioning="none"`
- **THEN** the framework SHALL NOT emit anchor inline styles and the menu position SHALL be fully controlled by consumer CSS

### Requirement: Overlay components shall ship as headless/themed pairs per the foundation contract [REQ-UIOVERLAY-011]

- **Boundary**: `api`

Modal, Drawer, Dropdown, and `ToastHost` SHALL ship as headless (behavior-only, `data-state`, class pass-through) and themed (token defaults) pairs exported at `webcompy.ui`, themed layers supplying overridable transition classes. Backdrops SHALL use `rgba(0, 0, 0, 0.5)` scrims; panels, borders, `--shadow-lg`, and dismiss controls SHALL meet WCAG 2.1 AA contrast in both themes.

#### Scenario: [API] Themed Modal uses Teleport, Transition, and tokens

- **WHEN** a themed Modal opens
- **THEN** its content SHALL render under the document body via Teleport with the default transition classes applied during open/close
- **AND** its themed styles SHALL consume design tokens (including resolved `--shadow-lg`)
- **AND** its backdrop SHALL be a dark translucent scrim in both themes and its panel text and close controls SHALL meet WCAG 2.1 AA contrast in light and dark themes

### Requirement: Tooltip SHALL render a non-modal accessible overlay via shared anchor positioning [REQ-UIOVERLAY-012]

- **Boundary**: `end-user`

`Tooltip` SHALL render `role="tooltip"` via `Teleport(to="body")` and `Transition`, opening on hover/focus and closing on leave/blur/`Escape` with listener teardown. It SHALL support `placement` (`"top"`, `"bottom"`, `"left"`, `"right"`), `align` (`"start"`, `"end"`), `positioning="anchor"|"none"` (zero inline styles in SSR/`"none"`), `data-state="open"|"closed"`, and hydration-stable IDs (omitting `aria-describedby` while closed/unmounted).

#### Scenario: [EndUser] Tooltip opens on hover/focus, closes on Escape, and omits inline anchor styles in SSR

- **WHEN** `Tooltip` opens on hover/focus, closes on `Escape`, and renders in SSR or `positioning="none"`
- **THEN** `role="tooltip"`, `aria-describedby`, and `data-state` SHALL transition deterministically, listeners SHALL tear down on close/unmount, closed/unmounted triggers SHALL omit dangling `aria-describedby`, and SSR/`"none"` SHALL emit zero inline anchor styles

### Requirement: Popover SHALL render a non-modal interactive overlay with overlay lifecycle invariants [REQ-UIOVERLAY-013]

- **Boundary**: `end-user`

`Popover` SHALL render an interactive panel (`role="dialog"`, `aria-haspopup="dialog"`) via `Teleport(to="body")` and `Transition`, toggling on trigger click (`stopPropagation()`), closing on outside-click/`Escape` (handing off between sibling triggers) with listener teardown. It SHALL support `placement`/`align`, `positioning="anchor"|"none"` (zero inline styles in SSR/`"none"`), `data-state="open"|"closed"`, and omit `aria-controls` while closed/unmounted.

#### Scenario: [EndUser] Popover toggles on click, closes on outside click or Escape, and omits inline anchor styles in SSR

- **WHEN** `Popover` toggles via its trigger, closes via outside-click or `Escape`, unmounts, and renders in SSR or `positioning="none"`
- **THEN** `aria-expanded`, `aria-controls`, and `data-state` SHALL stay synchronized, listeners SHALL tear down on close/unmount, closed triggers SHALL omit dangling `aria-controls`, and SSR/`"none"` SHALL emit zero inline anchor styles

### Requirement: Tooltip and Popover SHALL enforce cls styling hooks and three-namespace parity [REQ-UIOVERLAY-014]

- **Boundary**: `api`

`Tooltip` and `Popover` SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui` (`ui.<Name> is ui.components.<Name>`, `is not ui.headless.<Name>`).

#### Scenario: [API] Tooltip and Popover cls hooks and three-namespace parity hold

- **WHEN** `Tooltip` and `Popover` render with `TypedDict` `cls`/`cls_*` props, receive legacy `class_name`/`class_*`, and are imported from all three namespaces
- **THEN** user classes SHALL follow defaults, legacy props SHALL raise `TypeError`, and three-namespace identity/separation and custom-element tags SHALL hold
