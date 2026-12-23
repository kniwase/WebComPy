# signal-stream-testing Specification

## Purpose

Verification specification for `signal-stream` requirements: each requirement traces exactly one `REQ-SIGSTR-*` requirement to deterministic tier-1 pass criteria using controlled iterators and scheduler completion, with no wall-clock thresholds.

## Requirements

### Requirement: to_signal bridging verification [TEST-SIGSTR-001]

- **Traces**: `REQ-SIGSTR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; initial value before consumption, ordered item delivery, equal consecutive item suppression, clean exhaustion finished state
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with controlled async and plain iterables drained through the scheduler to completion, the value signal starts at the mandatory initial, follows each item in order, suppresses notification for equal consecutive items, and settles finished with no error on exhaustion.

#### Scenario: Traced requirement 001 holds

- **WHEN** controlled iterables with fixed sequences and equal consecutive items are drained to completion
- **THEN** initial value, item order, notification sequence, and finished and error signals SHALL match exactly

### Requirement: to_signal error and cancellation verification [TEST-SIGSTR-002]

- **Traces**: `REQ-SIGSTR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; mid-stream source exception capture, no exception propagation, `aclose` cancellation without error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a source raising after yielding stores that exception on the error signal with finished set and no propagation, and cancellation through `aclose()` leaves error unset and finished false.

#### Scenario: Traced requirement 002 holds

- **WHEN** a controlled source raises mid-stream and a second source is cancelled through `aclose()`
- **THEN** value, error identity, finished state, and absence of propagated exceptions SHALL match exactly

### Requirement: to_reactive_list accumulation verification [TEST-SIGSTR-003]

- **Traces**: `REQ-SIGSTR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; arrival-order accumulation with duplicates, `maxlen` newest-item retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: controlled sources drained to completion append every item in arrival order with duplicates preserved, and an integer `maxlen` retains only the newest items.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled sources with duplicate items and a bounded variant are drained to completion
- **THEN** unbounded and bounded items lists SHALL equal the expected sequences exactly

### Requirement: to_async_iter bridging verification [TEST-SIGSTR-004]

- **Traces**: `REQ-SIGSTR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; ordered write delivery, equal consecutive write deduplication, `emit_initial` current value, bounded queue oldest-item drop
- **Pass-Criteria**: The traced behavior SHALL hold exactly: controlled signal writes are received in order by awaiting iterator items, equal consecutive writes yield at most one item, `emit_initial` yields the current value first, and a bounded queue drops its oldest buffered item.

#### Scenario: Traced requirement 004 holds

- **WHEN** controlled signal writes, equal writes, an initial-value read, and buffered writes past a bound are awaited from the iterator
- **THEN** received item sequences SHALL match the expected values exactly

### Requirement: Bridge lifecycle teardown verification [TEST-SIGSTR-005]

- **Traces**: `REQ-SIGSTR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; component-destroy bridge teardown, standalone `aclose` teardown
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a bridge created in a constructed component context stops delivering updates after the destroy lifecycle runs, and a standalone bridge keeps delivering until `aclose()` completes, proven by exact value snapshots at scheduler completion.

#### Scenario: Traced requirement 005 holds

- **WHEN** a context-bound bridge is destroyed and a standalone bridge is closed after controlled scheduler steps
- **THEN** value snapshots and post-teardown delivery counts SHALL match exactly

### Requirement: Hydration transfer exclusion verification [TEST-SIGSTR-006]

- **Traces**: `REQ-SIGSTR-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; static generation payload absence of bridged entry, `to_signal` bridged value non-transferability
- **Pass-Criteria**: The traced behavior SHALL hold exactly: static generation of a page using `to_signal` produces a hydration payload with no entry carrying the bridged value as transferable state.

#### Scenario: Traced requirement 006 holds

- **WHEN** a page using `to_signal` over a controlled finite source is statically generated in-process
- **THEN** the hydration payload SHALL contain no transferable entry for the bridged value
