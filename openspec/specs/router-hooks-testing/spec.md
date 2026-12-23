# router-hooks-testing Specification

## Purpose

Verification specification for `router-hooks`: each requirement traces exactly one `REQ-RHOOKS-*` requirement to deterministic, environment-independent pass criteria exercisable on CPython with a fake history port, without a browser, network access, or wall-clock thresholds.

## Requirements

### Requirement: navigation guard verification [TEST-RHOOKS-001]

- **Traces**: `REQ-RHOOKS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `False` guard cancellation, normalized guard arguments, later guard short-circuit, `True` and `None` allowance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a guard returning `False` receives the normalized `(from_path, to_path)`, cancels navigation, stops later guards, and fires no after callbacks; guards returning `True` and `None` in sequence all run and navigation proceeds.

#### Scenario: Traced requirement 001 holds

- **WHEN** guards returning `False`, `True`, and `None` are registered in sequence on a fake history port router
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: after-navigation callback verification [TEST-RHOOKS-002]

- **Traces**: `REQ-RHOOKS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; committed path after-callback delivery, registration order, cancelled navigation silence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after callbacks receive the committed normalized target path in registration order on success, and receive no call for a cancelled navigation target.

#### Scenario: Traced requirement 002 holds

- **WHEN** multiple after callbacks are appended and navigation to one path succeeds while another is cancelled
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: error callback verification [TEST-RHOOKS-003]

- **Traces**: `REQ-RHOOKS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `True` error handler suppression, handler short-circuit after suppression, `False` and `None` propagation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an error handler returning `True` receives the raised exception instance and suppresses it with handler execution stopped there; handlers returning `False` and `None` leave the same exception propagating.

#### Scenario: Traced requirement 003 holds

- **WHEN** navigation raises and handlers return `True`, and separately handlers return `False` and `None`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: synchronous dispatch verification [TEST-RHOOKS-004]

- **Traces**: `REQ-RHOOKS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; synchronous fast-path completion, awaitable guard deferral
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with only synchronous guards, URL update, route signal value, and after callback calls are all complete at navigation-call return; with an awaitable guard, none of them is applied before that awaitable resolves.

#### Scenario: Traced requirement 004 holds

- **WHEN** navigation runs with synchronous guards and separately with an awaitable guard
- **THEN** every stated pass criterion SHALL hold with exact value equality at each observation point

### Requirement: hash and history mode verification [TEST-RHOOKS-005]

- **Traces**: `REQ-RHOOKS-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; hash and history mode path parity, hash prefix and base segment stripping, trailing slash normalization
- **Pass-Criteria**: The traced behavior SHALL hold exactly: guards and after callbacks receive identical normalized paths in `"hash"` and `"history"` modes, with no hash prefix or base URL segment and with a trailing slash on the pathname.

#### Scenario: Traced requirement 005 holds

- **WHEN** the same navigation runs on a hash-mode router and a history-mode router with identical guard registration
- **THEN** every stated pass criterion SHALL hold with exact string equality between modes

### Requirement: plugin initialization access verification [TEST-RHOOKS-006]

- **Traces**: `REQ-RHOOKS-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; plugin initialization router access, guard persistence across navigations
- **Pass-Criteria**: The traced behavior SHALL hold exactly: during plugin init inside app construction, `app.router` is the configured router instance; a guard appended there fires on every later navigation and persists across repeated navigations.

#### Scenario: Traced requirement 006 holds

- **WHEN** an app is constructed with a plugin that appends a guard via `app.router` and navigation runs twice
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: request-clone hook inheritance verification [TEST-RHOOKS-007]

- **Traces**: `REQ-RHOOKS-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; pre-clone hook inheritance, clone-to-source isolation, source-to-clone isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: hooks appended to the source router before cloning run on clone navigation with the same arguments; appending to the clone leaves source list contents unchanged, and appending to the source afterwards leaves the clone list contents unchanged.

#### Scenario: Traced requirement 007 holds

- **WHEN** a guard is appended to the source router, a request-scoped clone is created, and each list is appended to afterwards
- **THEN** every stated pass criterion SHALL hold with exact list equality

### Requirement: guard redirect verification [TEST-RHOOKS-008]

- **Traces**: `REQ-RHOOKS-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; string redirect guard chain re-run, history replacement without push, redirect loop exception after depth 10
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a string guard result re-runs the full guard chain for the redirect target, records a replaced history entry and no pushed entry for the original target, and a looping chain raises `WebComPyRouterException` to error handlers once its depth exceeds 10.

#### Scenario: Traced requirement 008 holds

- **WHEN** a guard redirects `/admin` to `/login` and separately guards redirect `/a` and `/b` to each other in a loop
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: latest-wins supersession verification [TEST-RHOOKS-009]

- **Traces**: `REQ-RHOOKS-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; superseded chain path retention, URL and route signal retention, after-callback suppression for superseded chain
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after a newer navigation completes, a superseded pending chain resolving as allowed leaves the current path, pushed URL list, route signal, and after callback calls exactly as the newer navigation left them.

#### Scenario: Traced requirement 009 holds

- **WHEN** navigation A pends on an awaitable guard, navigation B completes, and then A's guard resolves as allowed
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: guard exception routing verification [TEST-RHOOKS-010]

- **Traces**: `REQ-RHOOKS-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; synchronous guard exception propagation, unchanged path on failure, handler suppression without navigation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a synchronous guard raise with no suppressing handler propagates the original exception with the path unchanged; a synchronous or awaited guard raise with a handler returning `True` reaches that handler and applies no navigation.

#### Scenario: Traced requirement 010 holds

- **WHEN** synchronous and awaited guards raise, with and without a suppressing error handler
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: browser URL ownership verification [TEST-RHOOKS-011]

- **Traces**: `REQ-RHOOKS-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; allowed push entry, redirect replace entry, cancelled and superseded no-write, programmatic-link parity, browser traversal exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake history port records one pushed entry for a normal allowed navigation to a changed path, one replaced entry for a redirect, no entries for a cancelled or superseded navigation, identical entries for programmatic and link-initiated navigation, and no guard calls or writes for browser history traversal.

#### Scenario: Traced requirement 011 holds

- **WHEN** allowed, redirected, cancelled, superseded, programmatic, and browser-traversal navigations run against a fake history port
- **THEN** every stated pass criterion SHALL hold with exact list equality

### Requirement: verb-named hook registration verification [TEST-RHOOKS-012]

- **Traces**: `REQ-RHOOKS-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; verb method callable identity, interleaved decorator and `append` FIFO order, verb cancel and redirect parity, verb after and error hook parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each verb method returns the identical callable (`is` equality) as decorator and direct call; interleaved verb registration and `append(...)` yields `[guard_a, guard_b, guard_c]` in FIFO order; verb cancelling, redirecting, after, and error hooks behave identically to list registration.

#### Scenario: Traced requirement 012 holds

- **WHEN** hooks are registered via decorators, direct verb calls, and list `append(...)`, then cancelling, redirecting, successful, and failing navigations run
- **THEN** every stated pass criterion SHALL hold with exact identity and list equality

### Requirement: verb-registered clone inheritance verification [TEST-RHOOKS-013]

- **Traces**: `REQ-RHOOKS-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; verb-registered clone inheritance, inherited-before-clone-added order, inherited error hook routing, clone verb append isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a clone inherits verb-registered before, after, and error hooks, executes inherited before clone-added hooks, routes a clone guard exception to the inherited error hook, and verb appends on the clone leave source lists unchanged.

#### Scenario: Traced requirement 013 holds

- **WHEN** verb hooks are registered on a source router, a clone is created, further verb hooks are appended on the clone, and successful and failing navigations run on the clone
- **THEN** every stated pass criterion SHALL hold with exact list and call-sequence equality
