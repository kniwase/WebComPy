# async-component-setup-testing Specification

## Purpose

Verification specification for `async-component-setup`: each requirement traces exactly one `REQ-ASETUP-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython renderer tests using fake ports, without a browser or network access.

## Requirements

### Requirement: async setup definition verification [TEST-ASETUP-001]
- **Traces**: `REQ-ASETUP-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; async setup deferred creation + first-render await, sync setup immediate creation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: async body execution count is `0` at creation and `1` after first render with the awaited value in rendered DOM content; sync body count is `1` at creation.

#### Scenario: Traced requirement 001 holds
- **WHEN** async and sync components are created and rendered under a test renderer
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: two-phase initialization verification [TEST-ASETUP-002]
- **Traces**: `REQ-ASETUP-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unresolved pre-render state, first-render resolution, repeated-render single-execution guard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: before first render no template content exists and body count is `0`; after render body count is `1`; a second render keeps body count at `1`.

#### Scenario: Traced requirement 002 holds
- **WHEN** an async component is rendered twice without a Suspense ancestor
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Suspense resolution ownership verification [TEST-ASETUP-003]
- **Traces**: `REQ-ASETUP-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; active Suspense `True`, outside `False`/absent, nested scope restoration, cancelled-resolution scope disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: descendants observe the resolving key as `True` during Suspense resolution and as `False` or absent outside; nested scopes restore the outer value; cancelled browser resolution disposes its scope and does not swap fallback to children.

#### Scenario: Traced requirement 003 holds
- **WHEN** resolution is observed inside, outside, nested inside, and removed from Suspense boundaries
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: unresolved traversal safety verification [TEST-ASETUP-004]
- **Traces**: `REQ-ASETUP-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unresolved pre-render traversal safety, pending-setup collection + fallback, post-render template presence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: traversal before first render raises no `AttributeError` or `TypeError`, collects the pending setup, shows fallback content, and template content appears only after render completes.

#### Scenario: Traced requirement 004 holds
- **WHEN** a Suspense subtree containing an unresolved async component is traversed before render
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: async callable type acceptance verification [TEST-ASETUP-005]
- **Traces**: `REQ-ASETUP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; sync callable `ComponentGenerator`, async callable `ComponentGenerator`, original-callable definition marker
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync and async callables both produce a `ComponentGenerator`; the component-definition marker is present on each original callable.

#### Scenario: Traced requirement 005 holds
- **WHEN** sync and async setup functions are decorated and their original callables are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: async context hooks and DI verification [TEST-ASETUP-006]
- **Traces**: `REQ-ASETUP-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; body-registered hooks, active context + parent DI injection, destroy effect cleanup, async-result transfer capture
- **Pass-Criteria**: The traced behavior SHALL hold exactly: body-registered `on_before_rendering` fires; the active context is the component's own context; the injected parent value equals the provided value; body effects clean up on destroy; async result count after resolution is `1`.

#### Scenario: Traced requirement 006 holds
- **WHEN** async and sync components register hooks, effects, DI values, and an async result, then render and are destroyed
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: render state bundle verification [TEST-ASETUP-007]
- **Traces**: `REQ-ASETUP-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; creation `context` + `effect_scope` identity, callable `framework_cleanup`, effect-before-user destroy order
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the bundled `context` and `effect_scope` are the component creation instances, `framework_cleanup` is callable, and destroy order is effect cleanup before the user destroy hook.

#### Scenario: Traced requirement 007 holds
- **WHEN** a component render state is inspected and the component is destroyed after creating an effect and a destroy hook
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: component context activation verification [TEST-ASETUP-008]
- **Traces**: `REQ-ASETUP-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; normal-exit restoration, exception-exit restoration + propagation, nested child-to-parent restoration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: inside a block the active context and scope equal the state values; after normal exit, exception exit, and nested exit the previous values are restored exactly and the exception propagates.

#### Scenario: Traced requirement 008 holds
- **WHEN** nested and exception-raising component context blocks are entered and exited
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Suspense parallel context verification [TEST-ASETUP-009]
- **Traces**: `REQ-ASETUP-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; concurrent context/DI isolation, post-resolution lifecycle hook capture
- **Pass-Criteria**: The traced behavior SHALL hold exactly: concurrently resolved bodies capture their own component names and DI values with no cross-reads, and body-registered hooks fire after resolution.

#### Scenario: Traced requirement 009 holds
- **WHEN** two async components resolving in parallel under Suspense record context names, injected values, and hook firings
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: async setup failure verification [TEST-ASETUP-010]
- **Traces**: `REQ-ASETUP-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; setup-exception propagation, single destroy-hook run, listener/scope disposal, zero partial DOM or parent attachment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: first render raises the setup exception, the destroy hook runs exactly once, registered window listeners are removed, and the component is absent from parent children with no mounted partial content.

#### Scenario: Traced requirement 010 holds
- **WHEN** a failing async setup registers a listener and a destroy hook, then its first render runs
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: decorator preserves async verification [TEST-ASETUP-011]
- **Traces**: `REQ-ASETUP-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; original callable coroutine + marker preservation, non-coroutine `ComponentGenerator`, rendering-context instantiation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the original async callable has the component-definition marker and is a coroutine function, the returned generator is not a coroutine function, and calling it in a rendering context returns a component instance.

#### Scenario: Traced requirement 011 holds
- **WHEN** an async setup function is decorated and both callables and a created instance are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality
