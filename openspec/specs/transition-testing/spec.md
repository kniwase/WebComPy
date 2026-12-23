# transition-testing Specification

## Purpose

Verification specification for `transition`: each requirement traces exactly one `REQ-TRANS-*` requirement to deterministic pass criteria. All TEST-TRANS-001 to TEST-TRANS-009 are tier-1: CPython tests with an injected fake transition port providing a logical frame queue and virtual clock, per-node computed-style tables, dispatched end events, and a fake media-query port. No real browser animation frames, painting, or elapsed-time assertions are required, because frame swaps are driven by flushing the injected frame queue and finalization by advancing the injected virtual clock or dispatching an at-target end event.

## Requirements

### Requirement: Enter sequence verification [TEST-TRANS-001]

- **Traces**: `REQ-TRANS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial `enter-from` class, frame-flushed `enter-active`/`enter-to` swap, timeout class cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after the signal change the node carries only the enter-from class, flushing the injected frame queue replaces it with the enter-active and enter-to classes on the same node, and advancing the virtual clock to the scheduled timeout removes all three classes.

#### Scenario: Traced requirement 001 holds

- **WHEN** a child appears by signal change with an injected fake transition port
- **THEN** class lists before the frame flush, after the flush, and after virtual-clock advance to the timeout SHALL match expectations exactly

### Requirement: Leave sequence verification [TEST-TRANS-002]

- **Traces**: `REQ-TRANS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `None`-triggered delayed leave + `on_leave_end`, parent Transition removal immediate teardown
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the node stays mounted through leave-from and the frame-flushed leave-active and leave-to classes, virtual-clock advance to the timeout removes it once, destroys its consumers, and runs a provided `on_leave_end` once; removing the Transition itself removes the child with no leave classes and no `on_leave_end` run.

#### Scenario: Traced requirement 002 holds

- **WHEN** the generator returns `None`, and in a separate case the Transition itself is removed while a child is mounted
- **THEN** node presence, class lists, consumer-destruction records, and `on_leave_end` call counts SHALL match expectations exactly for each case

### Requirement: Node accounting verification [TEST-TRANS-003]

- **Traces**: `REQ-TRANS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; active-leave stable sibling accounting, post-leave single parent re-index
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the trailing sibling index is unchanged and no re-index is recorded during the leave, and advancing the virtual clock past the leave timeout records exactly one re-index with the trailing sibling immediately after the empty slot.

#### Scenario: Traced requirement 003 holds

- **WHEN** a leaving Transition sits between two siblings and the injected frame queue and virtual clock are driven to leave completion
- **THEN** sibling indices and the recorded re-index count SHALL match expectations exactly at each step

### Requirement: Replacement and interruption verification [TEST-TRANS-004]

- **Traces**: `REQ-TRANS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; different-tag sequential leave-then-enter, same-tag during-leave deferred enter, same-tag steady-state in-place patch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a different-tag replacement is absent until the old leave timeout fires on the virtual clock and then enters; a same-tag result during leave stays pending until leave completes, then mounts and enters; a same-tag result outside leave patches the same node with no classes, swaps the inner structure, and fires the patched child's rendering hooks.

#### Scenario: Traced requirement 004 holds

- **WHEN** replacement, same-tag-during-leave, and same-tag patch cases are driven through signal changes, frame flushes, and virtual-clock advances
- **THEN** node identity, slot occupancy, class lists, inner structure, and hook records SHALL match expectations exactly for each case

### Requirement: Steady initial render verification [TEST-TRANS-005]

- **Traces**: `REQ-TRANS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; SSR steady-state render, hydration adoption without animation, initial browser render without animation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: server-rendered HTML, hydrated content, and the first browser render contain the child with no enter or leave classes, and flushing frames and advancing the virtual clock afterwards adds none.

#### Scenario: Traced requirement 005 holds

- **WHEN** the three initial-render paths render a present child and the fake port is flushed and advanced
- **THEN** rendered markup and class lists SHALL match expectations exactly, with no transition class present

### Requirement: Validation verification [TEST-TRANS-006]

- **Traces**: `REQ-TRANS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; invalid child shapes (`multi-node`/text/signal/string), missing/empty `name`, invalid `duration` (bool/negative/non-numeric/non-finite), non-callable `on_leave_end`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: multi-node dynamic, text, signal, and string results raise `WebComPyException` with the prior tree intact; missing or empty `name`, boolean, negative, non-numeric, or non-finite `duration`, and non-callable `on_leave_end` each raise `WebComPyException` at construction or evaluation.

#### Scenario: Traced requirement 006 holds

- **WHEN** each invalid child shape and each invalid prop value in the boundary classes is supplied
- **THEN** the raised exception type and the unchanged prior tree SHALL match expectations exactly for each case

### Requirement: Duration resolution verification [TEST-TRANS-007]

- **Traces**: `REQ-TRANS-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; explicit positive vs zero `duration`, multi-layer end-event/timeout resolution, infinite animation exclusion, unstyled immediate warning fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: explicit duration finalizes at its virtual-clock timeout or first at-target end event regardless of styles; explicit zero finalizes at frame swap with no warning; styled layers need all counted end events or the longest-layer timeout (duration-plus-delay, repeat-last delay, infinite excluded); no styled layer warns once and finalizes immediately.

#### Scenario: Traced requirement 007 holds

- **WHEN** explicit, zero, styled multi-layer, infinite-animation, and no-style fixtures are driven by frame flushes, dispatched at-target end events, and virtual-clock advances
- **THEN** finalization points, remaining classes, and warning records SHALL match expectations exactly for each fixture

### Requirement: Reduced motion and disabled port verification [TEST-TRANS-008]

- **Traces**: `REQ-TRANS-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; reduced-motion media query skip, disabled transition port immediate mount/removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with the fake media port reporting reduced motion, and separately with the fake transition port disabled, an appearing child mounts with no transition classes and a disappearing child is removed immediately, with no frame or timeout callback required.

#### Scenario: Traced requirement 008 holds

- **WHEN** reduced motion is reported, and separately the transition port is disabled, while a child appears and disappears
- **THEN** node presence and empty class lists SHALL match expectations exactly without driving the frame queue or clock

### Requirement: Display warning verification [TEST-TRANS-009]

- **Traces**: `REQ-TRANS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `display: contents`/`none` warning + timeout finalization, box-generating `display` zero-warning sequence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with style-resolved duration and computed `display` set to `contents` or `none` in the fake style table, exactly one warning naming the transition is logged and the sequence finalizes when the virtual clock reaches the styled timeout; with a box-generating display, no warning is logged and the sequence runs normally.

#### Scenario: Traced requirement 009 holds

- **WHEN** `contents`, `none`, and box-generating display fixtures run a style-resolved sequence through frame flush and virtual-clock advance
- **THEN** warning counts and contents, class lists, and finalization SHALL match expectations exactly for each fixture
