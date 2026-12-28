# testing-module-testing Specification

## Purpose

Verification specification for the public testing package: each requirement traces exactly one `REQ-TESTMOD-*` requirement to deterministic, environment-independent pass criteria exercisable with CPython unit tests and fake ports, without a browser.

## Requirements

### Requirement: FakeDOMNode provision verification [TEST-TESTMOD-001]

- **Traces**: `REQ-TESTMOD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; nodeName nodeType and flags, text and attribute mutation counters, inherited tree and event operations
- **Pass-Criteria**: The traced behavior SHALL hold exactly: element nodeName and type match, counters increment on text and attribute writes, tree and event operations behave per the DOM contract.

#### Scenario: Traced requirement 001 holds
- **WHEN** the api behavior for fakedomnode provision is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeDOMNode splitText contracts verification [TEST-TESTMOD-002]

- **Traces**: `REQ-TESTMOD-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; code-unit boundary split, surrogate-pair split halves, invalid receiver TypeError, out-of-range IndexError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: boundary and surrogate splits produce exact receiver and tail text; invalid receivers and offsets raise the specified error types.

#### Scenario: Traced requirement 002 holds
- **WHEN** the api behavior for fakedomnode splittext contracts is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeBrowserDOMPort tree and listeners verification [TEST-TESTMOD-003]

- **Traces**: `REQ-TESTMOD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; appended node selector and id lookup, unmatched query none, document dispatch and idempotent cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: appended nodes are findable by selector and id, unmatched queries return nothing, document handlers dispatch once and cleanup is idempotent.

#### Scenario: Traced requirement 003 holds
- **WHEN** the contract behavior for fakebrowserdomport tree and listeners is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeBrowserHostPort sync scheduling and window listeners verification [TEST-TESTMOD-004]

- **Traces**: `REQ-TESTMOD-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; macro callback synchronous execution, global getter none return, window listener dispatch after partial cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: macro callbacks run synchronously, getters yield nothing, window handlers dispatch independently after partial cleanup.

#### Scenario: Traced requirement 004 holds
- **WHEN** the contract behavior for fakebrowserhostport sync scheduling and window listeners is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fake FFI and fetch ports verification [TEST-TESTMOD-005]

- **Traces**: `REQ-TESTMOD-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; FFI identical conversion and assignment update, canned response key lookup, unknown key exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: conversion returns the identical value, assignment updates the target, canned responses match by key, unknown keys raise a key error.

#### Scenario: Traced requirement 005 holds
- **WHEN** the contract behavior for fake ffi and fetch ports is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: format_html canonicalization verification [TEST-TESTMOD-006]

- **Traces**: `REQ-TESTMOD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; whitespace variant canonical equality, attribute-order variant canonical equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: whitespace and attribute-order variants format to byte-identical strings.

#### Scenario: Traced requirement 006 holds
- **WHEN** the api behavior for format_html canonicalization is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: mock_app_run restoration verification [TEST-TESTMOD-007]

- **Traces**: `REQ-TESTMOD-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; module import suppression inside context, normal exit restoration, exceptional exit restoration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: module-level run calls are suppressed inside the context and the original method is restored on normal and exceptional exit.

#### Scenario: Traced requirement 007 holds
- **WHEN** the api behavior for mock_app_run restoration is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Scope helper factory and isolation verification [TEST-TESTMOD-008]

- **Traces**: `REQ-TESTMOD-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid override application and invalid filtering, app reuse across contexts, render context scope isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid overrides apply and invalid ones are filtered, the app is reusable, and contexts have isolated scopes.

#### Scenario: Traced requirement 008 holds
- **WHEN** the api behavior for scope helper factory and isolation is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: render_app_html one-call SSR verification [TEST-TESTMOD-009]

- **Traces**: `REQ-TESTMOD-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; returned HTML route server equality, render context disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: returned HTML equals route server HTML and the render context is disposed.

#### Scenario: Traced requirement 009 holds
- **WHEN** the api behavior for render_app_html one-call ssr is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: run_sync loop handling verification [TEST-TESTMOD-010]

- **Traces**: `REQ-TESTMOD-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; no-running-loop result return, running-loop patch and result, single-patch boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: results return in both loop states and a running loop is patched at most once.

#### Scenario: Traced requirement 010 holds
- **WHEN** the api behavior for run_sync loop handling is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: create_test_asgi_app pipeline verification [TEST-TESTMOD-011]

- **Traces**: `REQ-TESTMOD-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; successful rendered response text, dependency injection per request, fresh disposed context per request
- **Pass-Criteria**: The traced behavior SHALL hold exactly: responses are successful with rendered text, provided values inject, and each request uses a fresh disposed context.

#### Scenario: Traced requirement 011 holds
- **WHEN** the contract behavior for create_test_asgi_app pipeline is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: TestRenderer rendering contract verification [TEST-TESTMOD-012]

- **Traces**: `REQ-TESTMOD-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; query count class HTML tree equality, immediate post-event mutation, assertion helper agreement
- **Pass-Criteria**: The traced behavior SHALL hold exactly: queries, counts, classes, HTML, and immediate post-event mutations match the rendered tree exactly.

#### Scenario: Traced requirement 012 holds
- **WHEN** the api behavior for testrenderer rendering contract is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Canonical testing imports verification [TEST-TESTMOD-013]

- **Traces**: `REQ-TESTMOD-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; canonical package import success, legacy subpackage import failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: canonical package imports all succeed and legacy subpackage testing imports fail.

#### Scenario: Traced requirement 013 holds
- **WHEN** the api behavior for canonical testing imports is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeEventSourcePort scripting verification [TEST-TESTMOD-014]

- **Traces**: `REQ-TESTMOD-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; matching registration delivery without network, non-matching registration isolation, idempotent cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: scripted deliveries reach only matching live registrations with no network access and idempotent cleanup.

#### Scenario: Traced requirement 014 holds
- **WHEN** the contract behavior for fakeeventsourceport scripting is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeWebSocketPort scripting verification [TEST-TESTMOD-015]

- **Traces**: `REQ-TESTMOD-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; scripted delivery order, sent frame order, close code and reason equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: deliveries, sent-frame order, and close code and reason match scripted inputs exactly.

#### Scenario: Traced requirement 015 holds
- **WHEN** the contract behavior for fakewebsocketport scripting is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeFetchPort streaming verification [TEST-TESTMOD-016]

- **Traces**: `REQ-TESTMOD-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; text and binary chunk order, canned body single-chunk degradation, unknown stream key error, close abort recording
- **Pass-Criteria**: The traced behavior SHALL hold exactly: scripted chunks yield in order, canned bodies degrade to one chunk, unknown keys raise, and close records the abort.

#### Scenario: Traced requirement 016 holds
- **WHEN** the contract behavior for fakefetchport streaming is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: InProcessWorkerPort execution and sharing verification [TEST-TESTMOD-017]

- **Traces**: `REQ-TESTMOD-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; binary value round-trip, handler error RPC error surface, shared server channel multiplexing, parent-scope fake port injection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: binary round-trips, handler errors surface as RPC errors, shared servers multiplex, and fake ports inject in handlers.

#### Scenario: Traced requirement 017 holds
- **WHEN** the contract behavior for inprocessworkerport execution and sharing is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: InProcessWorkerPort entrypoint resolution verification [TEST-TESTMOD-018]

- **Traces**: `REQ-TESTMOD-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default mode zero import, explicit and lazy single import caching, override and noop resolution skip, invalid target exception
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default mode imports nothing, explicit and lazy modes import and cache once, overrides and noop skip resolution, invalid targets raise.

#### Scenario: Traced requirement 018 holds
- **WHEN** the contract behavior for inprocessworkerport entrypoint resolution is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: InProcessWorkerPort built-in executor verification [TEST-TESTMOD-019]

- **Traces**: `REQ-TESTMOD-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; executor submission decoded result without registration, explicit override dispatch precedence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: executor submissions return decoded results without registration and explicit overrides dispatch instead.

#### Scenario: Traced requirement 019 holds
- **WHEN** the contract behavior for inprocessworkerport built-in executor is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: test_rpc_context lifecycle verification [TEST-TESTMOD-020]

- **Traces**: `REQ-TESTMOD-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; injected request response provider values, async exit callback execution order, sync exit with async callback error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: injected request, response, and provider values match inputs, async callbacks run on exit, and sync misuse raises.

#### Scenario: Traced requirement 020 holds
- **WHEN** the api behavior for test_rpc_context lifecycle is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Blob, file, download fakes and click verification [TEST-TESTMOD-021]

- **Traces**: `REQ-TESTMOD-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; renderer fake port exposure, download exact byte recording, click count and listener firing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: renderer exposes all fakes, downloads record exact bytes, and click increments the counter and fires listeners.

#### Scenario: Traced requirement 021 holds
- **WHEN** the contract behavior for blob, file, download fakes and click is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FakeIndexedDBPort quota and sharing verification [TEST-TESTMOD-022]

- **Traces**: `REQ-TESTMOD-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; worker write reads back identical bytes, quota overflow error with prior bytes unchanged
- **Pass-Criteria**: The traced behavior SHALL hold exactly: worker writes read back byte-for-byte, quota overflow raises with prior bytes unchanged.

#### Scenario: Traced requirement 022 holds
- **WHEN** the contract behavior for fakeindexeddbport quota and sharing is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fetch SSE pump drain guidance verification [TEST-TESTMOD-023]

- **Traces**: `REQ-TESTMOD-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pending drain while pump open, completion after connection close
- **Pass-Criteria**: The traced behavior SHALL hold exactly: drain remains pending while the pump is open and completes after connection close.

#### Scenario: Traced requirement 023 holds
- **WHEN** the api behavior for fetch sse pump drain guidance is exercised through the public testing API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Helper fake ports and restore_signal_values verification [TEST-TESTMOD-024]

- **Traces**: `REQ-TESTMOD-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; importability of all 7 symbols from `webcompy_testing`, `TestRendererResult` port exposure, `FakeMediaQueryPort.set_query` notification and unsubscribe
- **Pass-Criteria**: SHALL hold: all 7 symbols import from `webcompy_testing`; `TestRendererResult` exposes non-`None` `transition_port`, `media_query_port`, and `storage_port`; `set_query` updates `matches()` and notifies subscribers only while subscribed.

#### Scenario: Traced requirement 024 holds

- **WHEN** the helper fake ports and `restore_signal_values` are imported, `TestRenderer.render()` runs, and `FakeMediaQueryPort.set_query` fires before and after unsubscribe
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: FakeClipboardPort verification [TEST-TESTMOD-025]

- **Traces**: `REQ-TESTMOD-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `FakeClipboardPort` import, `noop == False`, `written` recording, `fail_with` exception without append, `TestRendererResult.clipboard_port` provisioning
- **Pass-Criteria**: SHALL hold: `FakeClipboardPort` imports from `webcompy_testing` with `noop == False`, records `written` strings on success, raises `fail_with` without appending on failure, and is exposed on `TestRendererResult.clipboard_port`.

#### Scenario: Traced requirement 025 holds

- **WHEN** `FakeClipboardPort` is imported and exercised through `TestRenderer.render()` in success and failure modes
- **THEN** every stated pass criterion SHALL hold with exact equality
