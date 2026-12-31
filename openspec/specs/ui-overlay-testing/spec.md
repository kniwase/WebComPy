# ui-overlay-testing Specification

## Purpose

Verification specification for `ui-overlay`: each requirement traces exactly one `REQ-UIOVERLAY-*` requirement to deterministic pass criteria. TEST-UIOVERLAY-001 to TEST-UIOVERLAY-004 and TEST-UIOVERLAY-006 to TEST-UIOVERLAY-011 are tier-1: CPython tests with a fake DOM, fake document and host ports (fake active element, dispatched document events, synthetic bounding rects), server rendering, and a virtual clock for toast timers; no browser, network, or elapsed-time assertion is required. TEST-UIOVERLAY-005 is tier-2 because the fake document port dispatches to handlers regardless of event phase, so capture-before-target ordering for the sibling-trigger case inherently requires real browser event dispatch in the Direct Pyodide harness.

## Requirements

### Requirement: Modal dialog accessibility contract verification [TEST-UIOVERLAY-001]

- **Traces**: `REQ-UIOVERLAY-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; dialog attributes and accessible name, Tab and Shift+Tab boundary cycling, empty-panel panel focus, pre-open focus restoration
- **Pass-Criteria**: SHALL hold exactly: dialog attributes and accessible name match inputs under the body; Tab/Shift+Tab at fake boundaries cycle the fake active element; an empty panel is active with `tabindex="-1"`; closing restores the pre-open active element.

#### Scenario: Traced requirement 001 holds

- **WHEN** a Modal opens over a focused trigger with two focusable descendants, Tab and Shift+Tab dispatch at the boundaries, an empty Modal opens, and each Modal closes
- **THEN** dialog attributes (`role="dialog"`, `aria-modal="true"`, `data-state="open"`, name), placement, fake active elements, and panel tabindex SHALL match expectations exactly at each step

### Requirement: Modal Escape and backdrop dismissal verification [TEST-UIOVERLAY-002]

- **Traces**: `REQ-UIOVERLAY-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; enabled Escape and backdrop single dismissal, disabled Escape and backdrop zero dismissal, close and unmount listener cleanup
- **Pass-Criteria**: SHALL hold exactly: Escape and backdrop dispatch invoke `on_close` once each when enabled (`close_on_escape`/`close_on_backdrop`) and zero times when disabled; after close or unmount zero dismissal listeners remain and redispatch invokes zero times.

#### Scenario: Traced requirement 002 holds

- **WHEN** Escape and backdrop-click dispatches run in enabled and disabled configurations, then the Modal closes and unmounts and the dispatches repeat
- **THEN** `on_close` call counts and document listener counts SHALL match expectations exactly for each case

### Requirement: Drawer edge panel verification [TEST-UIOVERLAY-003]

- **Traces**: `REQ-UIOVERLAY-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; default and configured edge attributes, inherited modal dialog and focus behavior, themed panel token rules, backdrop scrim equality
- **Pass-Criteria**: SHALL hold: `data-edge` equals each configured edge (default `right`) with Modal dialog/focus behavior under the body; themed panel rule contains `var(--space-5)`, `var(--color-bg-elevated)`, `var(--color-fg)`, border token, `var(--shadow-lg)`.

#### Scenario: Traced requirement 003 holds

- **WHEN** Drawers open at each edge value and the themed Drawer stylesheet rules are inspected
- **THEN** edge attributes, placement, dialog attributes, fake focus movement, and rule contents SHALL match expectations exactly
- **AND** Backdrop rule equals Modal's `rgba(0, 0, 0, 0.5)`.

### Requirement: Dropdown menu button pattern verification [TEST-UIOVERLAY-004]

- **Traces**: `REQ-UIOVERLAY-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; trigger/menu ARIA, propagation stop, closed-trigger arrows + `tabindex="-1"`, proxy-equal focus, disabled skip, list-style reset
- **Pass-Criteria**: SHALL hold: ARIA/`data-state` match, click stops propagation, closed-trigger arrows open and focus edges (`tabindex="-1"`), proxy-equal nodes advance/activate, disabled skipped, menu sets `list-style: none; margin: 0`.

#### Scenario: Traced requirement 004 holds

- **WHEN** a Dropdown with trigger and item slots (one disabled) receives closed-trigger `ArrowDown`/`ArrowUp`, opens by trigger click, receives Arrow/Home/End/Escape/Enter/Space keydowns (including with a distinct equal active-element wrapper), and the themed stylesheet is inspected
- **THEN** attribute values, `tabindex`, slot placement, document-listener call count, fake active elements, activation counts, close counts, and stylesheet declarations SHALL match expectations exactly

### Requirement: Dropdown outside interaction verification [TEST-UIOVERLAY-005]

- **Traces**: `REQ-UIOVERLAY-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; outside click single close, own-trigger single toggle, sibling-trigger close and open handoff, post-close outside click no-op
- **Pass-Criteria**: SHALL hold exactly in a real browser: outside click closes once; own-trigger click toggles once; sibling-trigger click closes the open menu and opens the sibling (exactly one `data-state="open"`); post-close outside click adds zero close invocations.

#### Scenario: Traced requirement 005 holds

- **WHEN** the Direct Pyodide browser harness dispatches a real outside click, an own-trigger click, and a sibling-trigger click against two rendered Dropdowns
- **THEN** open-state counts, per-instance close invocation counts, and final `data-state` values SHALL match expectations exactly for each case

### Requirement: Toast imperative queue verification [TEST-UIOVERLAY-006]

- **Traces**: `REQ-UIOVERLAY-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; push record fields/order, live-region/role attributes, dismiss text `"\u00d7"`, flex layout CSS rule, hidden-before-removal transition
- **Pass-Criteria**: SHALL hold: push appends records in order, host uses `aria-live="polite"` with variant roles, items show `data-state="visible"`, dismiss text equals `"\u00d7"`, toast CSS uses flex spacing, dismiss hides before removal.

#### Scenario: Traced requirement 006 holds

- **WHEN** a component pushes info and error toasts through the returned push function, renders the host, dismisses one toast through leave completion, and inspects the themed stylesheet
- **THEN** tuple shape, record fields and order, live-region and role attributes, dismiss glyph, flex layout declarations, data-state values, and queue contents SHALL match expectations exactly at each step

### Requirement: Toast auto-dismiss timer cleanup verification [TEST-UIOVERLAY-007]

- **Traces**: `REQ-UIOVERLAY-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; finite-duration deadline dismissal, none-duration persistence, manual dismiss and destruction timer cancellation, post-deadline no-op boundary
- **Pass-Criteria**: SHALL hold on the virtual clock: at its deadline a toast is `hidden` then removed at leave-end, while `None` duration survives the same advance; manual dismiss and destruction each leave zero pending timers.

#### Scenario: Traced requirement 007 holds

- **WHEN** toasts with a finite duration and `None` duration are pushed, one is manually dismissed, the owning component is destroyed, and the virtual clock advances past every deadline
- **THEN** queue contents, leaving flags, pending timer counts, dismissal counts, and error counts SHALL match expectations exactly at each step
- **AND** Later advances add zero dismissals and zero errors.

### Requirement: Overlay hydration-stable DOM ids verification [TEST-UIOVERLAY-008]

- **Traces**: `REQ-UIOVERLAY-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; pairwise distinct per-instance ids, aria-controls own-target resolution, sanitized id character boundary, server-client id-set equality
- **Pass-Criteria**: SHALL hold exactly: trigger/menu and panel/backdrop ids are pairwise distinct per component pair, `aria-controls` equals its own menu id, no id contains `#` or whitespace, and the SSR id set equals the fake-tree id set for the same structure.

#### Scenario: Traced requirement 008 holds

- **WHEN** a page renders two instances of each overlay component server-side and in the fake client tree
- **THEN** id values, pairwise distinctness, `aria-controls` targets, and SSR-to-client id-set equality SHALL match expectations exactly

### Requirement: Dropdown static render mode verification [TEST-UIOVERLAY-009]

- **Traces**: `REQ-UIOVERLAY-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unset render_closed closed absence, enabled render_closed hidden SSR and client presence, aria-controls in-DOM resolution, open transition-class omission
- **Pass-Criteria**: SHALL hold exactly: unset `render_closed` closed menu is absent in SSR and fake tree; enabled closed menu is present hidden in both with `aria-controls` resolving in-DOM; opening clears `hidden` with zero transition classes recorded.

#### Scenario: Traced requirement 009 holds

- **WHEN** closed and open Dropdowns render server-side and in the fake client tree with `render_closed` unset and enabled
- **THEN** SSR markup presence, `hidden` values, `aria-controls` resolution, and transition-class records SHALL match expectations exactly for each case

### Requirement: Dropdown trigger anchoring verification [TEST-UIOVERLAY-010]

- **Traces**: `REQ-UIOVERLAY-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; start and end rect-derived offsets, scroll and resize re-anchoring, post-close listener silent boundary, positioning none and SSR style omission
- **Pass-Criteria**: SHALL hold: open-menu `top`/`left` (start) or `top`/`right` (end) equal synthetic rect-derived px values; rect change plus scroll/resize updates style exactly; post-close scroll changes nothing.

#### Scenario: Traced requirement 010 holds

- **WHEN** the synthetic trigger rect changes between scroll and resize dispatches across start, end, none, closed, and server-rendered cases
- **THEN** menu style attribute values and listener effects SHALL match expectations exactly for each case
- **AND** `positioning="none"` and SSR emit no anchor style.

### Requirement: Overlay headless/themed pairs verification [TEST-UIOVERLAY-011]

- **Traces**: `REQ-UIOVERLAY-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; four-name headless and top-level resolution, headless versus themed class composition, backdrop and token rule contents, light and dark contrast ratios
- **Pass-Criteria**: SHALL hold: all four names resolve from `webcompy.ui` and the headless namespace; headless shows `data-state` plus consumer classes only, themed adds themed and default transition classes (consumer name replaces default).

#### Scenario: Traced requirement 011 holds

- **WHEN** headless and themed forms of each overlay render open and close with default and consumer transition names, stylesheet rules are inspected, and token contrast ratios are computed
- **THEN** resolved names, class lists, data-state values, rule contents, and ratio values SHALL match expectations exactly for each case
- **AND** Backdrop rules contain `rgba(0, 0, 0, 0.5)`, panels consume named tokens, both-theme contrast ratios at least 4.5.

### Requirement: Tooltip overlay lifecycle verification [TEST-UIOVERLAY-012]

- **Traces**: `REQ-UIOVERLAY-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="tooltip"`, `placement`/`align`, `Teleport`/`Transition`, closed `aria-describedby`, `positioning`, hover/focus/leave/blur/`Escape`, cleanup
- **Pass-Criteria**: SHALL hold: hover/focus opens `role="tooltip"` with `aria-describedby`; `Escape`/leave/blur closes, removes listeners, omits dangling `aria-describedby`; SSR/`"none"` emits zero inline styles.

#### Scenario: Traced requirement 012 holds

- **WHEN** `Tooltip` opens via hover/focus, closes via `Escape`/leave/blur, unmounts, and renders in SSR and `positioning="none"`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Popover overlay lifecycle verification [TEST-UIOVERLAY-013]

- **Traces**: `REQ-UIOVERLAY-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="dialog"`, `placement`/`align`, `Teleport`/`Transition`, `stopPropagation()`, closed `aria-controls`, simulated outside-click/`Escape`, cleanup, `positioning`
- **Pass-Criteria**: SHALL hold: click toggles (`stopPropagation()`); simulated outside-click/`Escape` closes, cleans listeners, omits `aria-controls`; SSR/`"none"` emits zero inline styles. Capture phase: `TEST-UIOVERLAY-FLOW-001`.

#### Scenario: Traced requirement 013 holds

- **WHEN** `Popover` toggles, receives simulated outside-click and `Escape`, unmounts, and renders in SSR and `positioning="none"`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Popover capture-phase outside interaction verification [TEST-UIOVERLAY-FLOW-001]

- **Traces**: `REQ-UIOVERLAY-013`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real-browser capture-before-target outside click, own-trigger toggle, sibling-trigger handoff between two `Popover` instances
- **Pass-Criteria**: SHALL hold in a real browser: outside click closes once; own-trigger click toggles once; sibling-trigger click closes the open popover and opens the sibling (at most one `data-state="open"`).

#### Scenario: Traced capture-phase Popover flow holds

- **WHEN** the Direct Pyodide browser harness dispatches real outside, own-trigger, and sibling-trigger clicks against two rendered `Popover` instances
- **THEN** open-state counts and final `data-state` values SHALL match expectations exactly

### Requirement: Tooltip and Popover API and three-namespace parity verification [TEST-UIOVERLAY-014]

- **Traces**: `REQ-UIOVERLAY-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation and `headless-*`/`webcompy-*` tags
- **Pass-Criteria**: SHALL hold: `Tooltip` and `Popover` append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` with `TypeError`, register `headless-*`/`webcompy-*`, and satisfy 3-namespace parity.

#### Scenario: Traced requirement 014 holds

- **WHEN** `Tooltip` and `Popover` are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly
