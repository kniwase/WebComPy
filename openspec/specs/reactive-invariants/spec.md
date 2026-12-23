# reactive-invariants Specification

## Purpose

Permanent graph mechanisms that observable scenarios cannot pin without naming private state: callback producer typing for dispatch, epoch and stale-flag discipline in the notification sweep, and inactive-edge skipping for consumers detached mid-sweep. Observable consequences are pinned by `REQ-REACT-013`, `REQ-REACT-014`, `REQ-REACT-015`, and `REQ-REACT-017`. Private symbols and source paths appear only in Scope lines and mechanism bodies here.

## Requirements

### Requirement: Callback consumer producer shall be typed as a value-bearing signal [INV-REACT-001]

- **Boundary**: `contract`
- **Scope**: `signal/_base.py` (`CallbackConsumerNode._producer`, `CallbackConsumerNode._dispatch`)

The `_producer` field and constructor parameter SHALL be typed `SignalBase[Any]`, so `_dispatch` reads `_producer._value` with no `isinstance` branch or cast. `producer_add_live_consumer` and `producer_update_value_version` SHALL remain valid because `SignalBase` subclasses `SignalNode`, and a `Computed` producer SHALL be accepted without coercion.

#### Scenario: [Contract] Dispatch reads the producer value without a type warning

- **WHEN** `CallbackConsumerNode._dispatch` reads `self._producer._value`
- **THEN** `uv run pyright` SHALL report no `reportAttributeAccessIssue` warning and no runtime `isinstance(self._producer, SignalBase)` branch SHALL be present

#### Scenario: [Contract] Producer retyping remains compatible with the signal graph API

- **WHEN** `CallbackConsumerNode.__init__` registers the producer with `producer_add_live_consumer(producer, self)`
- **THEN** the call SHALL remain valid and `producer_update_value_version(self._producer)` SHALL remain valid for the same reason

#### Scenario: [Contract] Computed producer is accepted unchanged

- **WHEN** a `Computed` producer is bound to a `CallbackConsumerNode`
- **THEN** the `SignalBase[Any]` field SHALL accept it without coercion and the `Computed` short-circuit in `_dispatch` SHALL continue to work

### Requirement: Epoch-clean nodes shall not retain or regain stale state in a sweep [INV-REACT-002]

- **Boundary**: `contract`
- **Scope**: `signal/_graph.py` (`producer_update_value_version`, `producer_notify_consumers`)

`producer_update_value_version` SHALL clear `dirty` on its `_epoch == last_clean_epoch` early return. `producer_notify_consumers` SHALL skip and clear such consumers at mark time, still propagate via `consumer_mark_dirty`, keep the `not consumer.dirty` collection predicate, and recompute nothing.

#### Scenario: [Contract] Early return clears a stale dirty flag

- **WHEN** `producer_update_value_version(C)` is called while `_epoch == C.last_clean_epoch` and `C.dirty` is `True`
- **THEN** the call SHALL set `C.dirty = False` before returning

#### Scenario: [Contract] Mark-time gate propagates without duplicate dispatch

- **WHEN** a collected consumer has `last_clean_epoch == _epoch` during `producer_notify_consumers`
- **THEN** the sweep SHALL NOT mark or dispatch that consumer again, SHALL leave `dirty = False`, and SHALL still propagate to its consumers through `consumer_mark_dirty`

### Requirement: Detached edges shall be skipped by in-flight sweeps [INV-REACT-003]

- **Boundary**: `contract`
- **Scope**: `signal/_graph.py` (`SignalEdge.active`, `_detach_consumer_edge`, `producer_notify_consumers`), `signal/_base.py` (`_notify_before_callbacks`)

Notification SHALL snapshot `SignalEdge` objects when collecting consumers, `_detach_consumer_edge` SHALL set `edge.active = False`, and both `producer_notify_consumers` and `_notify_before_callbacks` SHALL skip inactive edges before marking or dispatching.

#### Scenario: [Contract] Edge detached mid-sweep is skipped for after-update dispatch

- **WHEN** an edge is snapshotted by `producer_notify_consumers` and then detached before its turn
- **THEN** the sweep SHALL skip the inactive edge and SHALL NOT mark or dispatch its consumer

#### Scenario: [Contract] Edge detached mid-sweep is skipped for before-update dispatch

- **WHEN** an edge is snapshotted by `_notify_before_callbacks` and then detached before its turn
- **THEN** the notification SHALL skip the inactive edge and the before-update callback SHALL NOT fire
