## ADDED Requirements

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
