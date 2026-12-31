## MODIFIED Requirements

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

### Requirement: Toast shall provide an imperative queue rendered in a live region [REQ-UIOVERLAY-006]

- **Boundary**: `api`

`use_toast()` SHALL return `(push, state)` — `push(message, variant, duration)` (seconds, `float | None`; `None` disables auto-dismiss) appends to `toasts`, state `dismiss`. Host SHALL Teleport-render queue in `aria-live="polite"` region (error `role="alert"`, else `role="status"`); each toast SHALL expose `data-state="visible"`, flex layout, and a dismiss button (`aria-label="Dismiss"`, text `"\u00d7"`), marked `hidden` on dismiss before leave-end removal.

#### Scenario: [API] Push and render

- **WHEN** a component calls the push function with the message "Saved"
- **THEN** a toast with that message SHALL appear in the host's live region with a dismiss button whose text content equals `"\u00d7"`
- **AND** screen-reader announcements SHALL follow the live region's politeness
