# effect-testing Specification

## Purpose

Verification specification for `effect`: each requirement traces exactly one `REQ-EFFECT-*` requirement to deterministic tier-3 pass criteria, exercisable in-process without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: Automatic dependency tracking verification [TEST-EFFECT-001]

- **Traces**: `REQ-EFFECT-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; immediate initial execution, single re-run per tracked change, conditional branch dependency switch
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the effect runs once immediately with the initial value, re-runs once per tracked change, follows the branch-selected dependency after a flag flip, and does not run for the deselected signal.

#### Scenario: Traced requirement 001 holds

- **WHEN** effects record a single signal, then a flag-selected pair of signals, as each signal changes in turn
- **THEN** run counts and recorded values SHALL match expectations exactly at every step

### Requirement: Cleanup callback verification [TEST-EFFECT-002]

- **Traces**: `REQ-EFFECT-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; pre-execution cleanup ordering, `on_cleanup` fallback selection, disposal cleanup once, post-disposal silence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: cleanup precedes each re-execution, `on_cleanup` applies only when no callable is returned, disposal runs the pending cleanup exactly once, and later changes cause no further runs.

#### Scenario: Traced requirement 002 holds

- **WHEN** effects with returned and `on_cleanup` callbacks re-run on dependency changes and are then disposed by handle and by scope
- **THEN** cleanup order, exactly-once disposal counts, and post-disposal silence SHALL match expectations exactly

### Requirement: Scoped lifecycle verification [TEST-EFFECT-003]

- **Traces**: `REQ-EFFECT-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; scope disposal cleanup once, nested scope survival across outer disposal, inner scope disposal stop
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `scope.dispose()` runs each collected cleanup once and stops re-runs, an effect created in a nested scope survives outer disposal, and disposing the inner scope stops that effect.

#### Scenario: Traced requirement 003 holds

- **WHEN** effects are created in an active scope and in a nested scope, the outer scope is disposed, and then the inner scope is disposed
- **THEN** cleanup counts, continued nested runs after outer disposal, and silence after inner disposal SHALL match expectations exactly

### Requirement: Batched and synchronous execution verification [TEST-EFFECT-004]

- **Traces**: `REQ-EFFECT-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract`; host scheduler batched single flush, final-value observation without intermediate run, synchronous fallback without host scheduler
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a host scheduler, two synchronous changes produce one flush run observing the final value and none for the intermediate value; without one, each change re-runs synchronously before the setter returns.

#### Scenario: Traced requirement 004 holds

- **WHEN** two synchronous changes are applied with a recording fake host scheduler present, and again with no host scheduler available
- **THEN** flush counts, observed values, and synchronous completion SHALL match expectations exactly
