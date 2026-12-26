## ADDED Requirements

### Requirement: Tooltip trigger, Teleport/positioning, cleanup, and parity verification [TEST-UIOVERLAY-012]

- **Traces**: `REQ-UIOVERLAY-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="tooltip"`, `aria-describedby`, `Teleport`/`Transition`, `positioning`, listener cleanup, `cls`/`cls_*` & `class_name` `TypeError`, 3-namespace parity
- **Pass-Criteria**: SHALL hold: hover/focus opens, `Escape`/leave/blur cleans listeners, SSR/`"none"` omits inline styles, `cls`/`cls_*` follow defaults (`class_name` `TypeError`), and 3-namespace parity holds.

#### Scenario: Traced requirement 012 holds

- **WHEN** `Tooltip` is tested across SSR, `positioning="anchor"|"none"`, focus/hover/`Escape`/unmount, and 3-namespace imports
- **THEN** ARIA linkage, `data-state`, scroll/resize listener cleanup, zero SSR inline styles, and `ui.Tooltip is ui.components.Tooltip` (`is not ui.headless.Tooltip`) SHALL hold

### Requirement: Popover toggle, Teleport/positioning, cleanup, and parity verification [TEST-UIOVERLAY-013]

- **Traces**: `REQ-UIOVERLAY-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `Teleport`/`Transition`, `aria-controls`/`aria-expanded`, outside-click/scroll/resize cleanup, `positioning`, `cls`/`cls_*` & `class_name` `TypeError`, 3-namespace parity
- **Pass-Criteria**: SHALL hold: click toggles state, outside-click/`Escape` cleans listeners, SSR/`"none"` omits inline styles, `cls`/`cls_*` follow defaults (`class_name` `TypeError`), and 3-namespace parity holds.

#### Scenario: Traced requirement 013 holds

- **WHEN** `Popover` is tested across SSR, `positioning="anchor"|"none"`, click/outside-click/`Escape`/unmount, and 3-namespace imports
- **THEN** ARIA attributes, `data-state`, capture-phase outside-click and scroll/resize teardown, zero SSR inline styles, and `ui.Popover is ui.components.Popover` (`is not ui.headless.Popover`) SHALL hold
