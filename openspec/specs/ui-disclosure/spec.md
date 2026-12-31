# UI Disclosure & Feedback Components Specification

## Purpose

First-party disclosure and feedback components — Tabs, Collapse, Accordion, Alert, Progress, Badge, Skeleton, and Card — as headless/themed pairs built on the UI primitives foundation. The headless layer owns behavior and ARIA (tablist keyboard contract, animated disclosure through Transition, announcement roles, progressbar state), and the themed layer composes it with token-based defaults delivered through the primitives stylesheet. Panels and disclosure content follow the reactive contracts with per-instance hydration-stable DOM ids, and the family is re-exported at the `webcompy.ui` top level.

## Requirements

### Requirement: Tabs shall implement the tablist accessibility contract [REQ-UIDISC-001]

- **Boundary**: `end-user`

Tabs SHALL render `role="tablist"` containing `role="tab"` elements with `aria-selected` and `aria-controls` to their `role="tabpanel"`, plus `data-state="active"|"inactive"` on tabs and panels. All panels SHALL stay mounted; inactive panels SHALL carry boolean `hidden`. Active state SHALL support uncontrolled state, a signal-like value, or a plain value reporting through `on_select`.

#### Scenario: [EndUser] Panel state survives tab switches

- **WHEN** a user switches from tab A (with entered form text) to tab B and back to tab A
- **THEN** the input SHALL retain the entered text because panel A remained mounted and hidden while inactive

### Requirement: Tabs shall provide arrow-key navigation with automatic activation [REQ-UIDISC-002]

- **Boundary**: `end-user`

While focus is in the tablist, Left/Right arrows SHALL move focus to the previous/next tab with wrapping and SHALL activate it; Home/End SHALL jump to the first/last tab. Activation SHALL update reactive active state and the visible panel. The active tab SHALL carry `tabindex="0"` and inactive tabs `tabindex="-1"`.

#### Scenario: [EndUser] Arrow navigation wraps and activates

- **WHEN** focus is on the last of three tabs and the user presses Right Arrow
- **THEN** focus SHALL move to the first tab and the first tab SHALL become active

### Requirement: Tabs and Collapse shall generate per-instance hydration-stable DOM ids [REQ-UIDISC-003]

- **Boundary**: `api`

Tabs and Collapse SHALL derive generated ids (tablist, tab, panel, trigger, content) from the instance hydration-stable transfer id, sanitized for HTML id use, not from a name-only hash. Ids SHALL be unique per instance on a page and identical in server output and the hydrated client tree, so `aria-controls` and `aria-labelledby` resolve to the own instance.

#### Scenario: [API] Two tabs groups on one page have distinct ids

- **WHEN** two Tabs components render on the same page
- **THEN** their tab and panel elements SHALL have different `id` values
- **AND** each tab's `aria-controls` SHALL reference its own panel's id

### Requirement: Collapse shall provide an accessible animated disclosure [REQ-UIDISC-004]

- **Boundary**: `end-user`

Collapse SHALL render a trigger with `aria-expanded`/`aria-controls` opening a content region. Expansion SHALL animate through Transition (themed default: natural height, no measurement; SHALL be disable-able). Trigger SHALL expose `data-state="open"|"closed"`; mounted content SHALL expose `data-state="open"` and be removed once closed. Open state SHALL be reactive with a change callback.

#### Scenario: [EndUser] Trigger toggles content with state exposure

- **WHEN** a Collapse trigger is activated while closed
- **THEN** `aria-expanded` SHALL become true, the content SHALL expand with transition classes applied, and `data-state` SHALL read `open`

### Requirement: Accordion shall compose Collapse items with an open policy [REQ-UIDISC-005]

- **Boundary**: `api`

Accordion SHALL compose Collapse items under shared open state, supporting single-open (opening one closes others) and multi-open (default) policies. Item identity SHALL be key-based. The change callback SHALL report every item whose state changed, including items closed by the single-open policy.

#### Scenario: [API] Single-open policy closes siblings

- **WHEN** a single-open Accordion has item A open and the user opens item B
- **THEN** item A SHALL close and item B SHALL be the only open item

#### Scenario: [API] Policy-driven closures reach the change callback

- **WHEN** a single-open Accordion with a change callback has item A open and the user opens item B
- **THEN** the callback SHALL be invoked for item A with closed state and for item B with open state

### Requirement: Alert shall map variants to announcement roles [REQ-UIDISC-006]

- **Boundary**: `end-user`

Headless Alert SHALL render inline feedback where error/warning variants use `role="alert"` and info/success use `role="status"`, announced at the role politeness. A dismiss action SHALL be available by prop as an accessible button; dismissing SHALL set boolean `hidden` on the root (removing it from the accessibility tree) and invoke the optional dismiss callback.

#### Scenario: [EndUser] Error alert announces assertively

- **WHEN** an Alert with the error variant renders
- **THEN** the element SHALL carry `role="alert"`

### Requirement: Progress shall expose determinate and indeterminate states with correct ARIA [REQ-UIDISC-007]

- **Boundary**: `api`

Progress SHALL render `role="progressbar"`, with `aria-label` when the label prop is supplied. Determinate SHALL set `aria-valuenow`/`aria-valuemin`/`aria-valuemax` from value/bounds, clamped to `[min, max]` (reversed bounds normalized). Value, bounds, and indeterminate SHALL accept signal-like values. Indeterminate SHALL omit `aria-valuenow`; modes SHALL expose matching `data-state`.

#### Scenario: [API] Determinate values are exposed

- **WHEN** a Progress renders with value 40 of 100
- **THEN** `aria-valuenow` SHALL be 40 with `aria-valuemin` 0 and `aria-valuemax` 100 (or the configured bounds)

#### Scenario: [API] Out-of-range values are clamped

- **WHEN** a Progress renders with value 150 of bounds 0 to 100
- **THEN** `aria-valuenow` SHALL be 100

### Requirement: Badge, Skeleton, and Card shall provide themed structural primitives [REQ-UIDISC-008]

- **Boundary**: `api`

Badge SHALL render a compact status label with variant styling hooks (unknown variant falling back to neutral). Skeleton SHALL render placeholders with `aria-hidden="true"`; callers SHALL pair them with an accessible loading indicator. Card SHALL render header/body/footer regions only for supplied slots, with class pass-through. None SHALL carry interaction state.

#### Scenario: [API] Skeleton is hidden from assistive technology

- **WHEN** a Skeleton renders inside a loading section
- **THEN** the placeholder elements SHALL carry `aria-hidden="true"`

### Requirement: Disclosure/feedback components shall ship as headless/themed pairs per the foundation contract [REQ-UIDISC-009]

- **Boundary**: `api`

Each family component SHALL exist in `webcompy.ui.headless` (behavior-only, `data-state`, class pass-through) and `webcompy.ui.components` composing it with primitives-stylesheet token defaults (Accordion trigger/inner-content padding keeping collapse animation; visible Skeleton contrast across themes). Only themed exports SHALL appear at `webcompy.ui`, equal to `webcompy.ui.components`.

#### Scenario: [API] Themed variants consume tokens

- **WHEN** any themed component of this family renders
- **THEN** its default styles SHALL consume design tokens and be overridable through class pass-through
- **AND** themed Accordion SHALL pad triggers and inner content wrappers without padding the grid collapse container itself
- **AND** themed Skeleton SHALL use a contrast-preserving background with a token fallback
