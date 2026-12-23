# loading-screen-testing Specification

## Purpose

Verification specification for `loading-screen`: each requirement traces exactly one `REQ-LOADING-*` requirement to deterministic pass criteria. `TEST-LOADING-002`, `TEST-LOADING-004`, `TEST-LOADING-005`, and `TEST-LOADING-006` are tier-2 because painted reveal, pointer hit testing, computed dormant styles, and fade transitions inherently require the real Direct Pyodide browser harness. The remaining checks are tier-1 with generated HTML strings, manifest assertions, or a fake DOM driven by fake scheduler and animation-frame steps, without network access. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: Presentation modes verification [TEST-LOADING-001]

- **Traces**: `REQ-LOADING-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; auto prerendered content resolution, auto non-prerendered overlay resolution, explicit overlay override, mode chrome match
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated pages carry mode values matching the resolved mode for auto with pre-rendered content (`content`), auto without pre-rendered content (`overlay`), and explicit `overlay` on a pre-rendered page, with spinner or bar chrome matching the resolved mode.

#### Scenario: Traced requirement 001 holds

- **WHEN** generated HTML for the three mode cases is inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Grace period before loading chrome appears verification [TEST-LOADING-002]

- **Traces**: `REQ-LOADING-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; slow boot reveal-step visible chrome, fast boot pre-reveal no painted chrome, dormant styling pre-reveal absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the real browser harness, framework chrome and dormant styling have not been painted before the reveal step when boot completes first, and the active mode chrome becomes visible at the reveal step when boot is held in progress past it.

#### Scenario: Traced requirement 002 holds

- **WHEN** boot is held in progress through the reveal step and, separately, completes before that step
- **THEN** painted chrome presence SHALL match the stated before/after reveal-step outcomes exactly

### Requirement: Progress bar reflects honest completion verification [TEST-LOADING-003]

- **Traces**: `REQ-LOADING-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; stage ceiling progression, monotonic increase below current ceiling, below-full width before completion, stages disabled frame trickle without jumps
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a fake DOM driven by staged animation-frame and stage events, `--wc-progress` equals the completed stage ceiling fraction at each stage transition, increases monotonically without exceeding the current ceiling, stays below full width before completion, and with `stages` false advances by frame steps without stage jumps.

#### Scenario: Traced requirement 003 holds

- **WHEN** a fake-DOM bar receives stage transitions and frame steps with stages enabled and disabled
- **THEN** `--wc-progress` values SHALL match the stated fractions at each step exactly

### Requirement: Interaction policy during boot verification [TEST-LOADING-004]

- **Traces**: `REQ-LOADING-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; block click interception with scroll retained, passthrough native navigation, inert mount attribute, post-completion interception state removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the real browser harness, a click under default `block` does not navigate and the page remains scrollable, a click under `passthrough` navigates natively, `inert` is present on the mount during boot under `inert`, and all interception state is absent after completion.

#### Scenario: Traced requirement 004 holds

- **WHEN** links are clicked during held boot under each policy and boot then completes
- **THEN** navigation, mount attributes, and post-completion state SHALL match exactly

### Requirement: Dormant content treatment and wake-up transition verification [TEST-LOADING-005]

- **Traces**: `REQ-LOADING-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; muted opacity and saturation beyond reveal, wake to final even fade-first completion, fast boot no dormant flash, dormant false full vibrancy, custom selector treatment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the real browser harness, computed mount opacity and saturation are below final values past the reveal step, return to final values on completion even when the fade step ends first, never drop on fast boot or with `dormant` `False`, and do so at a custom selector.

#### Scenario: Traced requirement 005 holds

- **WHEN** held boot completes in the default, fast, disabled, and custom-selector cases
- **THEN** computed opacity and saturation SHALL match the stated muted and final outcomes at each staged event

### Requirement: Removal transition verification [TEST-LOADING-006]

- **Traces**: `REQ-LOADING-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; fading state before removal ordering, removal after fade step, aria-busy present during boot and absent after completion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in the real browser harness, the fading state is observed on the loading element before its removal, removal follows the fade step, and the mount `aria-busy` attribute is present during boot and absent after the completion sequence.

#### Scenario: Traced requirement 006 holds

- **WHEN** the first render completes in the browser harness
- **THEN** fading-before-removal ordering and `aria-busy` presence and absence SHALL match exactly

### Requirement: Theme-aware appearance verification [TEST-LOADING-007]

- **Traces**: `REQ-LOADING-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; light-dark theme token references, custom property overrides, dark theme selector scoping in overlay only, prefers-color-scheme fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated loading CSS references `light-dark()` theme tokens and `--wc-*` overrides, scopes the dark backdrop rule to `html[data-theme='dark']` in `overlay` mode only, and retains a `prefers-color-scheme` fallback path.

#### Scenario: Traced requirement 007 holds

- **WHEN** generated HTML for default and dark-theme pages is inspected
- **THEN** CSS token references and dark-rule scoping SHALL match exactly

### Requirement: Accessibility of the loading screen verification [TEST-LOADING-008]

- **Traces**: `REQ-LOADING-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; status role and stage label live region, sub-status initial aria-hidden, reduced motion zero spin trickle frames and no transitions, reveal step and stage text retained
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated markup gives the element `role="status"` with stage label inside and sub-status `aria-hidden`; reduced-motion CSS and fake-DOM checks show zero spin or trickle frame requests, no fade or dormant transitions, the reveal step retained, and stage text still settable.

#### Scenario: Traced requirement 008 holds

- **WHEN** generated markup and CSS are inspected and a fake DOM with reduced-motion matching receives stage events
- **THEN** roles, `aria-hidden` state, frame-request counts, and status text SHALL match exactly

### Requirement: Custom loading templates and toolkit contract verification [TEST-LOADING-009]

- **Traces**: `REQ-LOADING-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; preset structure output, string and file template resolution, zero or two contract ids failure, authored attribute preservation, status bar timeout reload hook behavior
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated pages contain each preset structure, string and file templates (file relative to the app package), generation fails naming `webcompy-loading` for zero or two such IDs, authored attributes are preserved, and status/bar/timeout/reload hooks act in fake-DOM steps.

#### Scenario: Traced requirement 009 holds

- **WHEN** preset, string-template, file-template, invalid-template, and hooked-template cases are generated and stepped in a fake DOM
- **THEN** markup, error identity, preserved attributes, and hook effects SHALL match exactly

### Requirement: LoadingController error accessibility, reload action, and completion observer verification [TEST-LOADING-010]

- **Traces**: `REQ-LOADING-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default stage message order, error substatus aria-hidden removal and timeout unhide, reload click single invocation, completion observer and listener disconnect
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a fake DOM with fake timers, default stage messages set in order, error writes sub-status text and removes only its `aria-hidden` while unhiding a timeout containing reload, a reload click calls page reload once, and `data-wc-complete` disconnects the observer and listener.

#### Scenario: Traced requirement 010 holds

- **WHEN** a fake-DOM controller receives stage, error, reload-click, and completion steps
- **THEN** texts, attributes, reload call count, and post-completion click effect SHALL match exactly

### Requirement: Staged progress driven by direct-Pyodide loader stages verification [TEST-LOADING-011]

- **Traces**: `REQ-LOADING-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default stage label mapping, configured message label override, packages-only sub-status acceptance, unknown key configuration error, stages false markup and label omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: fake-DOM stage steps set status text to default labels and to configured `messages` labels per stage, sub-status text is accepted only during `packages`, an unknown `messages` key raises a configuration error, and with `stages` false generation omits status markup and stage steps change no label or ceiling.

#### Scenario: Traced requirement 011 holds

- **WHEN** stage steps run with default messages, configured messages, an unknown key, and `stages` false
- **THEN** labels, sub-status visibility, error, and generated markup SHALL match exactly

### Requirement: Stall watchdog driven by direct-Pyodide boot activity verification [TEST-LOADING-012]

- **Traces**: `REQ-LOADING-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; one interval silence timeout reveal, intervening stage event reset including runtime_ready stages false, completion prevents reveal, zero timeout disabled
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a fake DOM with fake scheduler steps, one watchdog interval without a stage event reveals `[data-wc-timeout]`, intervening stage events (including `runtime_ready` with `stages` false) keep it hidden until a further full interval, completion prevents revelation, and `timeout_seconds` `0` disables it.

#### Scenario: Traced requirement 012 holds

- **WHEN** fake scheduler steps advance with and without intervening stage events, and with completion and disabled timeout
- **THEN** `[data-wc-timeout]` hidden state at each step SHALL match exactly
