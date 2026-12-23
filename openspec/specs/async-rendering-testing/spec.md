# async-rendering-testing Specification

## Purpose

Verification specification for `async-rendering`: each requirement traces exactly one `REQ-ASYNCR-*` requirement to deterministic pass criteria. Tier-1 tests run on CPython with server or fake ports and test renderers, without a browser or network. TEST-ASYNCR-001, TEST-ASYNCR-009, TEST-ASYNCR-012, TEST-ASYNCR-014, TEST-ASYNCR-015, TEST-ASYNCR-018, TEST-ASYNCR-020, TEST-ASYNCR-021, and TEST-ASYNCR-022 are tier-2 because they require the Direct Pyodide browser harness or real hydration. No wall-clock thresholds are used.

## Requirements

### Requirement: Async render pipeline verification [TEST-ASYNCR-001]

- **Traces**: `REQ-ASYNCR-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser-main non-blocking schedule, SSG awaited HTML parity, sync-only DOM parity, hydrated adopted child single-schedule + logged failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser-main startup schedules the root render without blocking, SSG output equals the synchronous-pipeline output node for node, a hooked inline chain is absent for an adopted dynamic child, and its scheduled failure is logged exactly once with no un-awaited warning.

#### Scenario: Traced requirement 001 holds

- **WHEN** the app starts in browser-main, SSG generates the same tree, a sync-only tree is awaited, and hydration adopts a child of a dynamic container whose scheduled render fails
- **THEN** scheduling state, HTML equality, DOM equality, scheduled-render count `1`, and error-log records SHALL match expectations exactly

### Requirement: Sync-only leaf default render verification [TEST-ASYNCR-002]

- **Traces**: `REQ-ASYNCR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; text leaf zero-await mount, void element zero-I/O mount, no-await async override equivalence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text and void leaf renders complete with zero await points and zero async I/O calls recorded, mounted node identity and position equal the pre-async result, and a custom no-await async override renders without any migration error.

#### Scenario: Traced requirement 002 holds

- **WHEN** a text element, a `br` element, and a custom element with a no-await async override render through the test renderer
- **THEN** await-point counts, async-I/O call counts, mounted positions, and override result SHALL match expectations exactly

### Requirement: Sequential sibling rendering verification [TEST-ASYNCR-003]

- **Traces**: `REQ-ASYNCR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; 3-sibling sequential order, list-order DOM positioning, mid-sequence exception abort, isolated parent context
- **Pass-Criteria**: The traced behavior SHALL hold exactly: three children start and complete in list order with no overlap, final DOM order equals list order, a failure in child 2 leaves child 3 unrendered and child 1 mounted, and each child observes the parent context with no sibling leakage.

#### Scenario: Traced requirement 003 holds

- **WHEN** three recording children render in order and a second tree fails in its middle child
- **THEN** start/completion order, DOM order, rendered set, mounted set, and observed contexts SHALL match expectations exactly

### Requirement: Async lifecycle hooks verification [TEST-ASYNCR-004]

- **Traces**: `REQ-ASYNCR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; sync inline hook, async before/after awaited hooks, deferred navigation after-hook macro task
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync hooks run inline with zero scheduling records, async hooks complete before and after render at their hook points with DOM equal to sync-hook output, and a deferred async after-hook runs only after the current execution through one macro task.

#### Scenario: Traced requirement 004 holds

- **WHEN** components with sync and async before/after hooks render and an async after-hook is deferred during navigation rendering
- **THEN** hook order, scheduling records, DOM equality, and deferred-hook completion order SHALL match expectations exactly

### Requirement: Context async hook acceptance verification [TEST-ASYNCR-005]

- **Traces**: `REQ-ASYNCR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; context-method async registration, decorator async registration, all three lifecycle hook kinds
- **Pass-Criteria**: The traced behavior SHALL hold exactly: async hooks registered via the context method and via decorator are stored, detected as async, and awaited during rendering for all three hook kinds with no registration error.

#### Scenario: Traced requirement 005 holds

- **WHEN** async before-rendering, after-rendering, and before-destroy hooks are registered by context method and by decorator and the component renders and is destroyed
- **THEN** stored callable identity, await counts, and hook execution records SHALL match expectations exactly

### Requirement: ComponentProperty async hook types verification [TEST-ASYNCR-006]

- **Traces**: `REQ-ASYNCR-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; sync-or-async zero-arg callable typing, all three `ComponentProperty` hook keys
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `ComponentProperty` types all three hook entries as sync-or-async zero-argument callables, and a type-checker run over a mapping passing async hooks reports zero errors for those entries.

#### Scenario: Traced requirement 006 holds

- **WHEN** a `ComponentProperty` mapping with async `on_before_rendering`, `on_after_rendering`, and `on_before_destroy` values is type-checked
- **THEN** the error count for those entries SHALL be `0` exactly

### Requirement: Async generate_html verification [TEST-ASYNCR-007]

- **Traces**: `REQ-ASYNCR-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; coroutine return type `str`, SSG page HTML parity, dev-server ASGI response parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `generate_html()` is a coroutine function returning `str`, SSG page output equals the expected HTML string exactly, and the dev-server response body equals the same generated HTML.

#### Scenario: Traced requirement 007 holds

- **WHEN** SSG requests a page through the serving app and the dev server ASGI handler serves the same page
- **THEN** return type, SSG HTML string, and response body SHALL match expectations exactly

### Requirement: Async generate_static_site verification [TEST-ASYNCR-008]

- **Traces**: `REQ-ASYNCR-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; coroutine signature, CLI `asyncio.run()` drive, complete multi-route file output before exit
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `generate_static_site()` is a coroutine function, the CLI entry drives it through `asyncio.run()`, and every registered route HTML file exists with expected content before the command exits.

#### Scenario: Traced requirement 008 holds

- **WHEN** `python -m webcompy generate` runs against a fixture app with multiple routes
- **THEN** the set of written HTML files and their contents SHALL match expectations exactly

### Requirement: app.run scheduling verification [TEST-ASYNCR-009]

- **Traces**: `REQ-ASYNCR-009`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; browser-main non-blocking mount + indicator removal, non-browser `WebComPyException` guard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in browser-main `app.run()` returns without blocking and the app mounts into the DOM with the loading indicator removed inside the pipeline, and outside browser-main it raises `WebComPyException` exactly once with no mount.

#### Scenario: Traced requirement 009 holds

- **WHEN** `app.run()` is called in the browser harness and again on CPython
- **THEN** mount presence, loading-indicator absence, return-without-blocking state, and the exception type SHALL match expectations exactly

### Requirement: Dynamic refresh environment verification [TEST-ASYNCR-010]

- **Traces**: `REQ-ASYNCR-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; CPython synchronous completion, construction-time async dispatch, render-time sync wrapper, duplicate-registration guard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: on CPython a list-signal change refreshes the DOM before the setter returns, construction-time registration dispatches the async refresh after sync dependents with deferred hooks scheduled, render-time registration without pending async setup uses the sync wrapper, and total registrations per element equal `1`.

#### Scenario: Traced requirement 010 holds

- **WHEN** repeat and switch signals change on CPython with construction-time and render-time registrations exercised in sequence
- **THEN** DOM state at setter return, dispatch order records, deferred-hook records, and registration counts SHALL match expectations exactly

### Requirement: Inline sync callback dispatch verification [TEST-ASYNCR-011]

- **Traces**: `REQ-ASYNCR-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; sync inline text update, async dispatcher delegation, direct subscription without wrappers, same-wave cascade
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a sync text callback updates the DOM before the setter returns, an async callback is delegated to the async dispatcher and completes before return on CPython, registration uses the subscription directly with zero wrapper conversions, and a cascading signal change propagates in the same wave.

#### Scenario: Traced requirement 011 holds

- **WHEN** sync, async, and cascading signal callbacks are registered and their signals are set on CPython
- **THEN** DOM values at return, completion flags, wrapper counts, and propagation order SHALL match expectations exactly

### Requirement: Hydration adoption guard verification [TEST-ASYNCR-012]

- **Traces**: `REQ-ASYNCR-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; non-hydrate render-only pass, first-render hydration adoption, repeated-render single-adoption guard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with hydration disabled zero children are adopted and no duplicate DOM nodes appear, and in hydration mode each child is adopted before rendering exactly once across repeated root renders.

#### Scenario: Traced requirement 012 holds

- **WHEN** the document root renders twice with hydration disabled and twice in browser hydration mode
- **THEN** adoption counts, DOM node counts, and adoption-before-render order SHALL match expectations exactly

### Requirement: Server awaited-chain verification [TEST-ASYNCR-013]

- **Traces**: `REQ-ASYNCR-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; SSR/SSG awaited multi-level chain, non-live-client hydration disabled, zero pending tasks at disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: SSR and SSG generation return only after every child render completes through the awaited chain, hydration stays disabled without a live client, and zero initial-render tasks remain pending at context disposal.

#### Scenario: Traced requirement 013 holds

- **WHEN** SSR and SSG render a multi-level tree on CPython and the render context is then disposed
- **THEN** completion flags at generation return, hydration state, and pending-task count `0` SHALL match expectations exactly

### Requirement: Identity-based cached node reuse verification [TEST-ASYNCR-014]

- **Traces**: `REQ-ASYNCR-014`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; present-but-falsy wrapper identity reuse, absent-node creation only, no detached duplicate
- **Pass-Criteria**: The traced behavior SHALL hold exactly: when the cached wrapper around a valid element evaluates falsy in the browser harness, lookup returns the identical cached node, element-creation count stays unchanged, and no detached duplicate enters the DOM.

#### Scenario: Traced requirement 014 holds

- **WHEN** DOM node lookup runs in the browser harness with a present-but-falsy cached wrapper
- **THEN** returned node identity, creation count, and DOM child count SHALL match expectations exactly

### Requirement: Identity-guarded repositioning verification [TEST-ASYNCR-015]

- **Traces**: `REQ-ASYNCR-015`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; absent cached node no-op, null/falsy parent no-op, truthy parent target-index placement
- **Pass-Criteria**: The traced behavior SHALL hold exactly: absent cached node is a no-op; a null or falsy parent is a no-op with the node unmoved; a truthy present parent receives the node at the exact target index.

#### Scenario: Traced requirement 015 holds

- **WHEN** repositioning runs in the browser harness against a falsy parent wrapper, an absent node, and an absent parent
- **THEN** final child order, index values, and error count `0` SHALL match expectations exactly

### Requirement: Reconcile orphan removal verification [TEST-ASYNCR-016]

- **Traces**: `REQ-ASYNCR-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; failed-primary-removal ownership fallback, intact following siblings, awaited document HTML generation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: when primary removal leaves a removed key's list item attached, the fallback removes exactly that owned node, following siblings keep their nodes and order, and document HTML generation awaits the async render and returns the HTML string.

#### Scenario: Traced requirement 016 holds

- **WHEN** a keyed list removes a middle key with primary removal forced to leave its node attached, and the document element then renders HTML
- **THEN** DOM contents, sibling order, awaited-render completion, and returned HTML type SHALL match expectations exactly

### Requirement: Environment-dependent async callback verification [TEST-ASYNCR-018]

- **Traces**: `REQ-ASYNCR-018`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser-main non-blocking schedule, CPython pre-return completion, server-Pyodide drain before serialization, sync-wrapper direct call, Python 3.14+ loop shutdown
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser-main schedules the hook without blocking while sync dependents finish first; CPython completes it before return with HTML reflecting mutations; server Pyodide drains scheduled work before serialization; the sync wrapper dispatches directly; Python 3.14+ shutdown raises zero timeout errors.

#### Scenario: Traced requirement 018 holds

- **WHEN** an async signal hook and a sync-wrapper refresh fire in browser-main, on CPython SSG, and during server-side Pyodide SSR, followed by nested-callback loop shutdown on Python 3.14+
- **THEN** completion timing flags, generated HTML, drain completion order, DOM state at return, and shutdown error count `0` SHALL match expectations exactly

### Requirement: Collection after drain verification [TEST-ASYNCR-019]

- **Traces**: `REQ-ASYNCR-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; render-drain-collect-dispose phase order, drained-task final signal values in payload
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the SSR pipeline order is render, scheduler drain, transfer-data collection, disposal, and the collected payload equals the final signal values set by drained tasks with zero values missing.

#### Scenario: Traced requirement 019 holds

- **WHEN** SSR generates a page whose drained async task sets signal values
- **THEN** recorded phase order and collected payload values SHALL match expectations exactly

### Requirement: Browser render-drain verification [TEST-ASYNCR-020]

- **Traces**: `REQ-ASYNCR-020`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; recursive render-marked drain, non-blocking plain task, completed-task skip, non-propagating failure, empty-queue return
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a render-only drain in the browser harness returns only after render-marked tasks including drain-scheduled ones finish, a long plain task does not block it, completed tasks are not awaited again, task failures do not propagate, and an empty drain returns immediately.

#### Scenario: Traced requirement 020 holds

- **WHEN** hydration render tasks, a recursive render task, a failing render task, and a long plain task are pending in the browser harness and render-only plus empty drains run
- **THEN** completion flags at return, propagated-exception count `0`, routed DOM content, and empty-drain result SHALL match expectations exactly

### Requirement: Loading reveal after hydration drain verification [TEST-ASYNCR-021]

- **Traces**: `REQ-ASYNCR-021`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; post-drain loading indicator removal, plain-task non-blocking, unchanged server awaited chain
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in browser hydration the loading indicator is removed only after scheduled renders complete with routed content queryable at removal, the drain ignores plain tasks, and on the server the awaited chain still completes before HTML return.

#### Scenario: Traced requirement 021 holds

- **WHEN** the browser harness hydrates an SSR page with scheduled route renders plus a pending plain task, and the server renders the same page
- **THEN** removal order versus completion flags, routed-content presence at removal, and server completion state SHALL match expectations exactly

### Requirement: Hydration mismatch aggregation verification [TEST-ASYNCR-022]

- **Traces**: `REQ-ASYNCR-022`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; clean empty report, single aggregated mismatch warning without DOM banner, closed-window no-op, pre-hydration/server empty report
- **Pass-Criteria**: The traced behavior SHALL hold exactly: clean hydration logs zero warnings with an empty `hydration_report`, mismatching hydration logs exactly one console warning with counts by all present kinds and components and zero error banners, post-window records are no-ops, and the report is empty before hydration and on the server.

#### Scenario: Traced requirement 022 holds

- **WHEN** browser hydration runs clean and mismatching cases, a mismatch is recorded after the window closes, and the report is read before hydration and on the server
- **THEN** warning count and text, banner count `0`, report records with kind/expected/actual/component id, and empty-report states SHALL match expectations exactly
