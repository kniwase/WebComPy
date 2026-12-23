# Spec Delta

## ADDED Requirements

### Requirement: Transition shall drive a Vue-compatible enter class sequence for appearing children [REQ-TRANS-001]

- **Boundary**: `api`

`Transition` SHALL be importable from `webcompy.elements`, accept a `name` prop and a generator returning at most one element or `None`. On a client-side appearance the node SHALL gain `{name}-enter-from`, swap at the next frame to `{name}-enter-active` and `{name}-enter-to`, then lose all three when duration resolves.

#### Scenario: [API] Enter sequence class order

- **WHEN** a signal toggles false to true and the generator yields a child with `name` set to `fade`
- **THEN** the mounted node SHALL first carry `fade-enter-from`
- **AND** at the next frame it SHALL carry `fade-enter-active` and `fade-enter-to` instead
- **AND** after duration resolves it SHALL carry none of the three classes

### Requirement: Transition shall intercept removal and drive a leave class sequence before deleting the node [REQ-TRANS-002]

- **Boundary**: `end-user`

When the generator returns `None` with a child mounted, the node SHALL gain `{name}-leave-from`, swap at the next frame to `{name}-leave-active` and `{name}-leave-to`, and stay mounted until duration resolves; only then SHALL it be removed and its consumers destroyed. A provided `on_leave_end` callable SHALL run once at leave completion.

#### Scenario: [EndUser] Leave sequence delays removal

- **WHEN** a signal toggles true to false with `name` set to `fade` while the child is mounted
- **THEN** the node SHALL remain with `fade-leave-from`, then `fade-leave-active` and `fade-leave-to` at the next frame
- **AND** it SHALL be removed, with its consumers destroyed, only after duration resolves

#### Scenario: [EndUser] Removing the Transition itself while a child is present

- **WHEN** the Transition element is removed from the tree while a child node is mounted
- **THEN** the child SHALL be removed and its consumers destroyed without a leave sequence or `on_leave_end`, leaving no orphaned node

### Requirement: Transition shall keep node accounting consistent during sequences [REQ-TRANS-003]

- **Boundary**: `contract`

During a sequence the Transition SHALL count as occupying one node so sibling positions stay valid. After leave removal it SHALL count as zero nodes and the parent SHALL re-index children exactly once, with no duplicated or skipped sibling position during a sequence.

#### Scenario: [Contract] Siblings stay stable during a leave

- **WHEN** a tree contains a text node, a Transition with a leaving child, and another text node in sequence
- **THEN** the trailing text node SHALL keep its position while the leave runs
- **AND** after leave completes the parent SHALL re-index once and the trailing node SHALL sit immediately after the empty slot

### Requirement: Child replacement shall be sequential, and interruption shall clean up [REQ-TRANS-004]

- **Boundary**: `end-user`

Replacement SHALL be sequential: the old child's leave SHALL complete before the new child's enter, never occupying the slot together. A different-tag result during leave SHALL finalize the leaving node first; a same-tag result during leave SHALL wait pending until leave ends, then enter. Outside leave, same-tag results SHALL patch in place with no classes.

#### Scenario: [EndUser] Replacement leaves then enters

- **WHEN** the generator yields element A and later yields a different-tag element B with no intervening `None`
- **THEN** A's leave sequence SHALL finish before B's enter sequence starts
- **AND** A's and B's nodes SHALL NOT occupy the Transition slot at the same time

#### Scenario: [EndUser] Same-tag update during leave does not interrupt

- **WHEN** a generator yields a `div` for either of two signals, both become false so it leaves, then the second becomes true during leave
- **THEN** the leaving node SHALL stay mounted until duration resolves
- **AND** it SHALL then mount again and run its enter sequence

#### Scenario: [EndUser] Same-tag patch renders new inner structure

- **WHEN** the generator re-yields a same-tag element whose inner `span` is replaced by an `em`
- **THEN** the node SHALL patch in place with no sequence, the new inner element SHALL appear, and the replaced one SHALL be removed
- **AND** the patched child's rendering hooks SHALL fire for the new inner structure

### Requirement: Transition shall render the steady state on initial render without an enter sequence [REQ-TRANS-005]

- **Boundary**: `end-user`

Server rendering, static generation, hydration adoption, and the first browser render SHALL render the current child with no transition classes and no enter sequence. Enter SHALL run only for children created by client-side state changes after the initial render.

#### Scenario: [EndUser] SSR output has no transition classes

- **WHEN** a page with a Transition and a present child is server-rendered
- **THEN** the HTML SHALL contain the child markup with no `{name}-enter-*` or `{name}-leave-*` class

#### Scenario: [EndUser] Hydrated content does not animate

- **WHEN** the app hydrates with a Transition whose child is already present
- **THEN** the child SHALL appear with no enter sequence and no transition classes

#### Scenario: [EndUser] First browser render does not animate

- **WHEN** a present-child Transition is part of the initial client-side render with no SSR
- **THEN** the child SHALL appear with no enter sequence and no transition classes

### Requirement: Transition shall validate the child shape and props [REQ-TRANS-006]

- **Boundary**: `api`

The generator SHALL return `None` or one single-node element, including a component root; multi-node dynamic elements, text, signals, and strings SHALL raise `WebComPyException` with no partial insertion. `name` SHALL be a non-empty string, `duration` a finite non-negative number if given, and `on_leave_end` callable if given.

#### Scenario: [API] Invalid child shape is rejected

- **WHEN** the generator returns a multi-node dynamic element instead of a single-node element
- **THEN** rendering or refreshing SHALL raise `WebComPyException` with no partial DOM insertion

#### Scenario: [API] Missing name is rejected

- **WHEN** `Transition({}, generator)` is constructed without a `name`
- **THEN** construction SHALL raise `WebComPyException`

### Requirement: Transition durations shall resolve from prop, browser computed styles, or immediate removal with timeout [REQ-TRANS-007]

- **Boundary**: `contract`

Duration SHALL resolve from an explicit `duration` prop first, else the longest computed-style layer via sync or async port resolution (duration plus delay, repeat-last delay, infinite animations counted for timeout but not end events), else zero with a warning and immediate finalization; explicit zero SHALL finalize with no warning. A timeout SHALL always finalize.

#### Scenario: [Contract] Explicit duration prop wins

- **WHEN** `Transition({"name": "fade", "duration": 100}, generator)` runs a leave sequence
- **THEN** the node SHALL be removed when the injected timeout for that duration fires, regardless of computed styles
- **AND** an explicit zero duration SHALL finalize at the frame swap with no warning logged

#### Scenario: [Contract] No applicable CSS removes immediately with a warning

- **WHEN** no `duration` prop is given and computed styles define no transition or animation
- **THEN** a warning SHALL be logged and the sequence SHALL finalize immediately

#### Scenario: [Contract] Timeout finalizes when end events never fire

- **WHEN** a sequence runs with a resolved positive duration and no end event is delivered to the child node
- **THEN** the timeout SHALL finalize the sequence when the injected clock reaches the resolved duration

#### Scenario: [Contract] Finalization waits for all transition layers

- **WHEN** computed styles declare two transition layers and only the shorter layer's end event is delivered at the node
- **THEN** the transition classes SHALL remain applied
- **AND** finalization SHALL wait for the longer layer's end event or the timeout

#### Scenario: [Contract] Infinite animation layers do not block finalization

- **WHEN** computed styles declare a finite transition layer alongside an infinite animation and the transition end event is delivered at the node
- **THEN** the sequence SHALL finalize without waiting for an animation end event
- **AND** with no end event, the timeout at the longest resolved layer SHALL finalize it

### Requirement: Transition shall honor prefers-reduced-motion via BrowserMediaQueryPort [REQ-TRANS-008]

- **Boundary**: `contract`

The media-query port SHALL report reduced motion for `prefers-reduced-motion: reduce` in the browser and `False` on the server. When reduced motion is preferred, or no enabled transition port is present, sequences SHALL be skipped: children SHALL mount and be removed immediately with no transition classes.

#### Scenario: [Contract] Reduced motion skips sequences

- **WHEN** the media preference is `prefers-reduced-motion: reduce` and a child appears and later disappears, or the transition port is disabled
- **THEN** the child SHALL mount and be removed immediately with no transition classes applied

### Requirement: Transition shall warn when the child's browser computed display prevents transitions [REQ-TRANS-009]

- **Boundary**: `api`

When duration resolves from computed styles with no explicit `duration`, a computed `display` of `contents` or `none` SHALL log a warning naming the transition and advising a box-generating display (for a component, a `display` argument such as `"block"`). The sequence SHALL still finalize via the timeout.

#### Scenario: [API] Warning for a layout-transparent component child

- **WHEN** a Transition wraps a component computing to `display: contents` and duration resolves from computed styles
- **THEN** a warning naming the transition and advising a box-generating display SHALL be logged
- **AND** the sequence SHALL finalize via the timeout without hanging

#### Scenario: [API] No warning for box-generating children

- **WHEN** a Transition wraps a child whose computed `display` generates a box, such as a component declared with `display="block"`
- **THEN** no display warning SHALL be logged and the class sequence SHALL run normally

## REMOVED Requirements

### Requirement: Transition shall drive a Vue-compatible enter class sequence for appearing children
**Reason**: Refreshed with a REQ-TRANS identifier, an `api` Boundary, and generator and frame-swap wording shortened.
**Migration**: Replaced by REQ-TRANS-001 in the ADDED Requirements of this delta.

### Requirement: Transition shall intercept removal and drive a leave class sequence before deleting the node
**Reason**: Refreshed with a REQ-TRANS identifier and an `end-user` Boundary; verified `on_leave_end` completion behavior added.
**Migration**: Replaced by REQ-TRANS-002 in the ADDED Requirements of this delta.

### Requirement: Transition shall keep node accounting consistent during sequences
**Reason**: Refreshed with a REQ-TRANS identifier and a `contract` Boundary.
**Migration**: Replaced by REQ-TRANS-003 in the ADDED Requirements of this delta.

### Requirement: Child replacement shall be sequential, and interruption shall clean up
**Reason**: Refreshed with a REQ-TRANS identifier and an `end-user` Boundary; private symbols and internal call paths removed.
**Migration**: Replaced by REQ-TRANS-004 in the ADDED Requirements of this delta.

### Requirement: Transition shall render the steady state on initial render without an enter sequence
**Reason**: Refreshed with a REQ-TRANS identifier and an `end-user` Boundary.
**Migration**: Replaced by REQ-TRANS-005 in the ADDED Requirements of this delta.

### Requirement: Transition shall validate the child shape and props
**Reason**: Refreshed with a REQ-TRANS identifier and an `api` Boundary; finite-duration and callable checks added.
**Migration**: Replaced by REQ-TRANS-006 in the ADDED Requirements of this delta.

### Requirement: Transition durations shall resolve from prop, browser computed styles, or immediate removal with timeout
**Reason**: Refreshed with a REQ-TRANS identifier and a `contract` Boundary; private method names removed and explicit-zero behavior corrected.
**Migration**: Replaced by REQ-TRANS-007 in the ADDED Requirements of this delta.

### Requirement: Transition shall honor prefers-reduced-motion via BrowserMediaQueryPort
**Reason**: Refreshed with a REQ-TRANS identifier and a `contract` Boundary; disabled-port skipping added.
**Migration**: Replaced by REQ-TRANS-008 in the ADDED Requirements of this delta.

### Requirement: Transition shall warn when the child's browser computed display prevents transitions
**Reason**: Refreshed with a REQ-TRANS identifier and an `api` Boundary; port class name removed from body.
**Migration**: Replaced by REQ-TRANS-009 in the ADDED Requirements of this delta.
