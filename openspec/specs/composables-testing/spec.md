# composables-testing Specification

## Purpose

Verification specification for `composables`: each requirement traces exactly one `REQ-COMPOSABLE-*` requirement to deterministic pass criteria. Tier-1 cases run in-process with fake component contexts, fake hydration payloads, and fake storage ports; the cross-tab storage-event case requires a real browser because the event source is a second tab.

## Requirements

### Requirement: reusable composable functions verification [TEST-COMPOSABLE-001]
- **Traces**: `REQ-COMPOSABLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; setup signal template rendering, hook registration firing order, `use_theme` signal/controller pair
- **Pass-Criteria**: The traced behavior SHALL hold exactly: returned signals render in templates, registered hooks fire in registration order, and the `use_theme` pair drives a theme-aware label and a click handler.

#### Scenario: Traced requirement 001 holds
- **WHEN** composables are called during setup through a fake component context
- **THEN** template values, hook firing order, and event-handler effects SHALL match expectations exactly

### Requirement: signal composables creation verification [TEST-COMPOSABLE-002]
- **Traces**: `REQ-COMPOSABLE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `use_state`/`use_reactive_list`/`use_reactive_dict` SSR transfer, `use_computed` non-transfer and outside-setup call, explicit transfer key
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each composable returns its stated reactive type, transferable values register for SSR transfer, `use_computed` does not, and an explicit key is recorded verbatim.

#### Scenario: Traced requirement 002 holds
- **WHEN** `use_state`, `use_computed`, `use_reactive_list`, and `use_reactive_dict` run during setup with and without explicit keys
- **THEN** returned types, registration state, and the explicit key SHALL match expectations exactly

### Requirement: two-tier creation API verification [TEST-COMPOSABLE-003]
- **Traces**: `REQ-COMPOSABLE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `webcompy` composable imports, `webcompy.signal` direct constructors for module/plugin/DI state with zero warnings, non-exported helper exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: composables import from `webcompy`, direct constructors import from `webcompy.signal` with zero warnings captured, and non-exported helpers are absent from the exported surface.

#### Scenario: Traced requirement 003 holds
- **WHEN** each tier is used for module state, plugin state, DI-provider state, and component state
- **THEN** warning capture SHALL be empty and the exported surface SHALL match the stated names exactly

### Requirement: standalone lifecycle hooks verification [TEST-COMPOSABLE-004]
- **Traces**: `REQ-COMPOSABLE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; decorator vs explicit context hook parity, outside-setup `LookupError`, nested child setup parent-context preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: decorator registration equals explicit registration, calls with no active context raise `LookupError`, and parent hooks survive a nested child setup unchanged.

#### Scenario: Traced requirement 004 holds
- **WHEN** hooks are registered by decorator, by explicit context, outside setup, and around a nested child setup
- **THEN** firing behavior, the `LookupError`, and parent-context restoration SHALL match expectations exactly

### Requirement: use_async_result reactive management verification [TEST-COMPOSABLE-005]
- **Traces**: `REQ-COMPOSABLE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; immediate mount fetch, `default` preservation across refetch, `watch`/manual refetch, `immediate=False` deferral, destroy watch cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: immediate execution follows first render, defaults and last-success values persist through refetch, watch changes and manual refetch re-execute, and destruction removes watch subscriptions.

#### Scenario: Traced requirement 005 holds
- **WHEN** succeeding, failing, watched, manually refetched, deferred, and destroyed async results run against fake async functions
- **THEN** state, data, and error values SHALL match expectations exactly at every step

### Requirement: use_async_result transfer opt-out verification [TEST-COMPOSABLE-006]
- **Traces**: `REQ-COMPOSABLE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default `transfer=True` payload inclusion, `transfer=False` SSR execution with payload omission, sensitive data absence in SSG HTML
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the default records the payload entry, `transfer=False` still executes for SSR/SSG rendering while the generated payload omits the result, and sensitive values are absent from static HTML.

#### Scenario: Traced requirement 006 holds
- **WHEN** the same fetcher renders through SSR/SSG generation with transfer on and off
- **THEN** payload presence and payload absence SHALL match expectations exactly

### Requirement: AsyncResult structured state verification [TEST-COMPOSABLE-007]
- **Traces**: `REQ-COMPOSABLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Computed[bool]` predicates, single-active-state mutual exclusion, failed refetch retaining prior `data` and storing `error`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: predicates are computed values mirroring `state`, exactly one active predicate holds after start, and a failed refetch retains the last successful data with the exception in `error`.

#### Scenario: Traced requirement 007 holds
- **WHEN** a result passes through pending, loading, success, and failing refetch in-process
- **THEN** predicate values, retained data, and the stored exception SHALL match expectations exactly

### Requirement: use_async side-effect verification [TEST-COMPOSABLE-008]
- **Traces**: `REQ-COMPOSABLE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; post-render fire-and-forget execution, `None` return value, no exposed result object
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the async function runs after rendering, the call returns `None`, and no result object is exposed.

#### Scenario: Traced requirement 008 holds
- **WHEN** `use_async` runs during setup against a recording fake async function
- **THEN** the recorded invocation and the `None` return SHALL match expectations exactly

### Requirement: AsyncState phases verification [TEST-COMPOSABLE-009]
- **Traces**: `REQ-COMPOSABLE-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; exact four `AsyncState` members, `PENDING -> LOADING -> SUCCESS` transition, `PENDING -> LOADING -> ERROR` transition
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the enum has exactly the four stated members, and a deferred result visits `PENDING`, `LOADING`, then `SUCCESS` or `ERROR` in order.

#### Scenario: Traced requirement 009 holds
- **WHEN** enum members are enumerated and a deferred result resolves and then fails
- **THEN** the member set and the visited state sequence SHALL match expectations exactly

### Requirement: AsyncResult without component context verification [TEST-COMPOSABLE-010]
- **Traces**: `REQ-COMPOSABLE-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; context-free `AsyncResult` construction, `refetch()` success/error transitions, data preservation and predicate updates
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a directly constructed `AsyncResult` transitions pending to loading to success or error with no active component context set.

#### Scenario: Traced requirement 010 holds
- **WHEN** `AsyncResult` is constructed and refetched in a plain unit test
- **THEN** state, data, error, and predicate values SHALL match expectations exactly

### Requirement: effect scope lifecycle verification [TEST-COMPOSABLE-011]
- **Traces**: `REQ-COMPOSABLE-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; setup effect dependency tracking, component destruction cleanup execution, post-destruction signal-change silence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: setup-created effects re-run on dependency changes, destruction removes subscriptions and runs cleanups, and later signal changes do not re-run disposed effects.

#### Scenario: Traced requirement 011 holds
- **WHEN** an effect is created during setup, its dependency changes, and the component is destroyed
- **THEN** run counts, cleanup invocation, and post-destruction silence SHALL match expectations exactly

### Requirement: composable primitives with scoped effects verification [TEST-COMPOSABLE-013]
- **Traces**: `REQ-COMPOSABLE-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; returned signal/effect primitives, in-component auto-cleanup on destroy, out-of-scope explicit scope disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a composable returns working signal primitives, in-component effects clean up on destruction, and out-of-scope effects run until explicitly disposed.

#### Scenario: Traced requirement 013 holds
- **WHEN** a counter-style composable runs inside setup and outside any scope, followed by explicit disposal
- **THEN** propagation, cleanup timing, and post-disposal silence SHALL match expectations exactly

### Requirement: use_theme pair verification [TEST-COMPOSABLE-014]
- **Traces**: `REQ-COMPOSABLE-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `use_theme` reactive signal, `set`/`toggle`/`cycle` updating `:root` `color-scheme` without `data-theme`, missing-manager `LookupError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the pair reflects the manager theme, `set`, `toggle`, and `cycle` update signal and the reactive `:root` `color-scheme` style rule without setting `data-theme`, and a missing manager raises `LookupError`.

#### Scenario: Traced requirement 014 holds
- **WHEN** `use_theme` runs against a fake manager, each controller method is invoked, and the manager is absent
- **THEN** signal values, the dynamic `:root` `color-scheme` style rule, absence of `data-theme`, and the `LookupError` SHALL match expectations exactly

### Requirement: use_theme DI scope sharing verification [TEST-COMPOSABLE-015]
- **Traces**: `REQ-COMPOSABLE-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; multi-component calls in one app DI scope, shared `ThemeManager` identity, cross-component theme visibility
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two calls in one app return signals bound to the identical manager instance, and a change through one is visible through the other.

#### Scenario: Traced requirement 015 holds
- **WHEN** two components in one fake app scope call `use_theme()`
- **THEN** manager identity and cross-component visibility SHALL match expectations exactly

### Requirement: use_theme import paths verification [TEST-COMPOSABLE-016]
- **Traces**: `REQ-COMPOSABLE-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `webcompy.ui.theme` and `webcompy.ui.composables` identical callable import, former private path `ImportError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: both public imports succeed, both names are the identical callable, and the former private path raises `ImportError`.

#### Scenario: Traced requirement 016 holds
- **WHEN** `use_theme` is imported from each public path and from the former private path in fresh interpreters
- **THEN** import success, callable identity, and the `ImportError` SHALL match expectations exactly

### Requirement: use_state factory-skip verification [TEST-COMPOSABLE-017]
- **Traces**: `REQ-COMPOSABLE-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; server execution and explicit/auto transfer, hydration factory-skip, outside-setup warning, non-callable `TypeError`, required-arg factory warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the server factory runs and transfers, hydration with a payload entry skips the factory, outside-setup calls warn and run, non-callable input raises `TypeError`, and required-argument factories warn at most.

#### Scenario: Traced requirement 017 holds
- **WHEN** `use_state` runs on the server path, the hydration path, outside setup, and with invalid factories
- **THEN** factory invocation counts, restored values, warnings, and exceptions SHALL match expectations exactly

### Requirement: use_reactive_list factory-skip verification [TEST-COMPOSABLE-018]
- **Traces**: `REQ-COMPOSABLE-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; hydration factory-skip, restored list mutation events, outside-setup warning and factory run
- **Pass-Criteria**: The traced behavior SHALL hold exactly: hydration skips the factory when a transferred list exists, restored lists mutate with normal change events, and outside-setup calls warn and run the factory.

#### Scenario: Traced requirement 018 holds
- **WHEN** `use_reactive_list` runs on server, hydration, mutation, and outside-setup paths
- **THEN** invocation counts, restored contents, events, and warnings SHALL match expectations exactly

### Requirement: use_reactive_dict factory-skip verification [TEST-COMPOSABLE-019]
- **Traces**: `REQ-COMPOSABLE-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; hydration factory-skip, restored dict mutation events, outside-setup warning and factory run
- **Pass-Criteria**: The traced behavior SHALL hold exactly: hydration skips the factory when a transferred dict exists, restored dicts mutate with normal change events, and outside-setup calls warn and run the factory.

#### Scenario: Traced requirement 019 holds
- **WHEN** `use_reactive_dict` runs on server, hydration, mutation, and outside-setup paths
- **THEN** invocation counts, restored contents, events, and warnings SHALL match expectations exactly

### Requirement: composable auto-key verification [TEST-COMPOSABLE-020]
- **Traces**: `REQ-COMPOSABLE-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `{module}:{lineno}:{col}` auto-key, same-line column disambiguation, `{module}:{lineno}` fallback, same-line collision single warning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: auto-keys equal `{module}:{lineno}:{col}` with distinct same-line keys, fallback keys equal `{module}:{lineno}`, and fallback collisions warn once per component.

#### Scenario: Traced requirement 020 holds
- **WHEN** composables are called at known module positions with and without column information
- **THEN** generated keys, collision warnings, and explicit-key disambiguation SHALL match expectations exactly

### Requirement: direct Signal construction verification [TEST-COMPOSABLE-021]
- **Traces**: `REQ-COMPOSABLE-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; direct `Signal(value)` zero warnings, subclass/helper construction, `use_state` zero warnings, `Signal[int]` annotation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: direct `Signal(value)` construction and internal composable construction capture zero framework `UserWarning` values, and `Signal[int]` annotation evaluates.

#### Scenario: Traced requirement 021 holds
- **WHEN** warnings are captured around direct construction, subclass construction, and `use_state` creation
- **THEN** the captured warning list SHALL be empty and the signals SHALL function normally

### Requirement: use_counter transfer exclusion verification [TEST-COMPOSABLE-022]
- **Traces**: `REQ-COMPOSABLE-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; zero transfer registration, zero warnings, `initial` reset across hydration setups, `increment`/`decrement` updates
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use_counter` registers nothing for transfer, emits no warning, resets to `initial` on every setup, and increment/decrement update the returned signal.

#### Scenario: Traced requirement 022 holds
- **WHEN** `use_counter` runs during repeated setups including a hydration-path setup
- **THEN** transfer registrations, warnings, reset values, and counter updates SHALL match expectations exactly

### Requirement: storage failure fallback verification [TEST-COMPOSABLE-023]
- **Traces**: `REQ-COMPOSABLE-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; corrupted JSON warning and default fallback, non-serializable assignment warning and write skip, zero raised exceptions
- **Pass-Criteria**: The traced behavior SHALL hold exactly: invalid stored JSON logs a warning and yields the default, a non-serializable assignment logs a warning and skips the write, and no failure raises to the caller.

#### Scenario: Traced requirement 023 holds
- **WHEN** corrupted stored JSON and a non-serializable assignment run against a fake storage port
- **THEN** log records, signal values, stored contents, and raised exceptions SHALL match expectations exactly

### Requirement: storage persistence verification [TEST-COMPOSABLE-024]
- **Traces**: `REQ-COMPOSABLE-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; JSON read or default fallback, update write-back, SSR no-op port, outside-setup call, SSR transfer exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: creation reads the JSON-decoded stored value or the resolved default, updates write JSON back through the port, no-op and absent ports access no browser storage, and storage signals stay out of SSR transfer.

#### Scenario: Traced requirement 024 holds
- **WHEN** local and session composables run against present, absent, no-op, and absent-port fake contexts
- **THEN** initial values, stored JSON strings, transfer registrations, and warnings SHALL match expectations exactly

### Requirement: cross-tab synchronization verification [TEST-COMPOSABLE-025]
- **Traces**: `REQ-COMPOSABLE-025`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; remote write without re-broadcast, removal/`clear` default reset, invalid JSON warning/reset, unregistered key ignore, server/scopeless no-listener
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a remote write updates the signal without write-back, removal and clear reset to the re-resolved default, corrupted payloads warn and reset, unregistered keys are ignored, and server or scopeless calls register no listener.

#### Scenario: Traced requirement 025 holds
- **WHEN** two real tabs share one origin and write, remove, clear, and corrupt keys, plus server and scopeless control cases
- **THEN** signal values, rendered output, stored contents, and listener registrations SHALL match expectations exactly
