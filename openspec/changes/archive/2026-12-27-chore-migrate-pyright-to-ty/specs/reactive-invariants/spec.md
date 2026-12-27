## MODIFIED Requirements

### Requirement: Callback consumer producer shall be typed as a value-bearing signal [INV-REACT-001]

- **Boundary**: `contract`
- **Scope**: `signal/_base.py` (`CallbackConsumerNode._producer`, `CallbackConsumerNode._dispatch`)

The `_producer` field and constructor parameter SHALL be typed `SignalBase[Any]`, so `_dispatch` reads `_producer._value` with no `isinstance` branch or cast. `producer_add_live_consumer` and `producer_update_value_version` SHALL remain valid because `SignalBase` subclasses `SignalNode`, and a `Computed` producer SHALL be accepted without coercion.

#### Scenario: [Contract] Dispatch reads the producer value without a type warning

- **WHEN** `CallbackConsumerNode._dispatch` reads `self._producer._value`
- **THEN** `uv run ty check` SHALL report no `missing-attribute` error and no runtime `isinstance(self._producer, SignalBase)` branch SHALL be present

#### Scenario: [Contract] Producer retyping remains compatible with the signal graph API

- **WHEN** `CallbackConsumerNode.__init__` registers the producer with `producer_add_live_consumer(producer, self)`
- **THEN** the call SHALL remain valid and `producer_update_value_version(self._producer)` SHALL remain valid for the same reason

#### Scenario: [Contract] Computed producer is accepted unchanged

- **WHEN** a `Computed` producer is bound to a `CallbackConsumerNode`
- **THEN** the `SignalBase[Any]` field SHALL accept it without coercion and the `Computed` short-circuit in `_dispatch` SHALL continue to work
