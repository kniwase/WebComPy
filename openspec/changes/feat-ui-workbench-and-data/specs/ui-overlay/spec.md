## ADDED Requirements

### Requirement: Tooltip SHALL display non-interactive contextual text anchored to its trigger [REQ-UIOVERLAY-012]

- **Boundary**: `end-user`

`Tooltip` SHALL render `role="tooltip"` via `Teleport` and `Transition` with hydration-stable `aria-describedby`, `data-state="open"|"closed"`, `positioning="anchor"|"none"` (no inline styles in SSR/`"none"`), hover/focus open, leave/blur/`Escape` close, scroll/resize cleanup on close/unmount, `cls`/`cls_*` (`ClassValue`, `class_name` `TypeError`), and 3-namespace exports.

#### Scenario: [EndUser] Focusing trigger opens Tooltip and Escape dismisses it with cleanup

- **WHEN** a user focuses a `Tooltip` trigger and then presses `Escape` or unmounts the component
- **THEN** the tooltip SHALL open with `data-state="open"` and hydration-stable `aria-describedby`, close with `data-state="closed"` on `Escape`, remove scroll/resize listeners on close/unmount, and emit zero inline anchor styles in SSR or `positioning="none"`

### Requirement: Popover SHALL display anchored interactive content with outside-click and Escape dismissal [REQ-UIOVERLAY-013]

- **Boundary**: `end-user`

`Popover` SHALL render an interactive panel via `Teleport` and `Transition` with hydration-stable `aria-controls`, `aria-haspopup`, `aria-expanded`, `data-state="open"|"closed"`, `positioning="anchor"|"none"` (zero inline anchor styles in SSR/`"none"`), capture-phase outside-click and scroll/resize listener teardown on close/unmount, `Escape` dismissal, `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`), and three-namespace exports.

#### Scenario: [EndUser] Popover opens on click and closes on outside interaction with cleanup

- **WHEN** a user clicks a `Popover` trigger and subsequently clicks outside the panel or unmounts
- **THEN** `Popover` SHALL toggle `aria-expanded` and `data-state`, bind hydration-stable `aria-controls`/`aria-haspopup`, remove capture-phase outside-click and scroll/resize listeners on close/unmount, and emit zero inline anchor styles in SSR or `positioning="none"`
