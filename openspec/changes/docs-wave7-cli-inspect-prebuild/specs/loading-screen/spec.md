# Spec Delta

## ADDED Requirements

### Requirement: Presentation modes [REQ-LOADING-001]

- **Boundary**: `api`

The loading `mode` SHALL be `overlay`, `content`, or `auto`, defaulting to `auto`. At HTML generation, `auto` SHALL resolve to `content` when the page contains pre-rendered content and to `overlay` otherwise; an explicit mode SHALL override `auto`.

#### Scenario: [API] Default mode resolves to content for prerendered pages

- **WHEN** a page is generated with pre-rendered content and no explicit loading mode is configured
- **THEN** the loading screen SHALL be generated in `content` mode (`data-wc-mode="content"`)

#### Scenario: [API] Default mode resolves to overlay without prerendered content

- **WHEN** a page is generated without pre-rendered content and no explicit loading mode is configured
- **THEN** the loading screen SHALL be generated in `overlay` mode (`data-wc-mode="overlay"`)

#### Scenario: [API] Explicit mode overrides auto resolution

- **WHEN** the loading configuration sets `mode` to `"overlay"` on a pre-rendered page
- **THEN** the loading screen SHALL be generated in `overlay` mode

### Requirement: Grace period before loading chrome appears [REQ-LOADING-002]

- **Boundary**: `end-user`

Framework loading chrome and the dormant treatment SHALL stay hidden until the reveal step, `reveal_delay_ms` after parse and defaulting to 350ms. If boot completes before that step, no chrome SHALL have been painted; if boot is still running at that step, the active mode's chrome SHALL appear.

#### Scenario: [EndUser] Fast cached boot shows no loading chrome

- **WHEN** the app finishes booting before the reveal step
- **THEN** no spinner, progress bar, status label, or dormant treatment SHALL have been painted

#### Scenario: [EndUser] Slow boot reveals loading chrome after the grace period

- **WHEN** boot is still in progress at the reveal step
- **THEN** the loading chrome for the active mode SHALL become visible

### Requirement: Progress bar reflects honest completion [REQ-LOADING-003]

- **Boundary**: `end-user`

In `content` mode, `[data-wc-bar]` SHALL expose `--wc-progress` as a fraction rising monotonically toward the current stage ceiling without exceeding it, applied through `transform`. The fill SHALL stay below full width before `data-wc-complete` and reach full width only there; with `stages` false it SHALL trickle toward the fixed ceiling.

#### Scenario: [EndUser] Bar advances on stage completion

- **WHEN** a boot stage completes and the next stage begins
- **THEN** the progress bar SHALL advance to at least the completed stage's ceiling

#### Scenario: [EndUser] Bar does not claim completion prematurely

- **WHEN** boot is in progress and `data-wc-complete` is not set
- **THEN** the progress bar SHALL remain below full width

#### Scenario: [EndUser] Stages disabled leaves the bar as pure trickle

- **WHEN** `stages` is `False` and boot is in progress
- **THEN** the progress bar SHALL progress by frame steps without stage-ceiling jumps
- **AND** it SHALL remain below full width until completion

### Requirement: Interaction policy during boot [REQ-LOADING-004]

- **Boundary**: `end-user`

In `content` mode, `interaction` SHALL be `block` (default), `inert`, or `passthrough`. `block` SHALL intercept pointer clicks through the transparent loading element while scrolling and reading remain possible; `inert` SHALL set `inert` on the mount element; `passthrough` SHALL intercept nothing. Completion SHALL lift the policy.

#### Scenario: [EndUser] Default block policy intercepts clicks

- **WHEN** a user clicks a link in the pre-rendered content during boot with the default configuration
- **THEN** the click SHALL NOT reach the application content
- **AND** scrolling and reading SHALL remain possible

#### Scenario: [EndUser] Passthrough policy leaves content interactive

- **WHEN** `interaction` is `"passthrough"` and a user clicks an anchor link during boot
- **THEN** the browser SHALL perform its native navigation

#### Scenario: [EndUser] Policy lifted on boot completion

- **WHEN** boot completes
- **THEN** any interception element or `inert` attribute SHALL be removed and full interactivity SHALL be restored

### Requirement: Dormant content treatment and wake-up transition [REQ-LOADING-005]

- **Boundary**: `end-user`

In `content` mode after the reveal step, pre-rendered content SHALL be muted by `--wc-dormant-opacity` and `--wc-dormant-saturation` unless `dormant` is `False`. On completion it SHALL wake to full vibrancy, completing that wake state even when the fade step ends first, and leave no muted styling afterward.

#### Scenario: [EndUser] Content is muted during a slow boot

- **WHEN** boot is in progress beyond the reveal step in `content` mode
- **THEN** the application content SHALL appear visually muted compared to its final state

#### Scenario: [EndUser] Wake-up transition on completion

- **WHEN** boot completes
- **THEN** the content SHALL animate to full vibrancy rather than snapping instantly
- **AND** the waking state SHALL persist until the transition completes even when the fade step is shorter

#### Scenario: [EndUser] No dormant flash on fast boot

- **WHEN** boot completes before the reveal step
- **THEN** the dormant treatment SHALL never have been painted

#### Scenario: [EndUser] Dormant treatment with a custom mount selector

- **WHEN** the app mounts at a custom selector such as `#my-widget` in `content` mode beyond the reveal step
- **THEN** the application content SHALL appear visually muted compared to its final state
- **AND** on boot completion the content SHALL transition to full vibrancy

#### Scenario: [EndUser] Dormant treatment disabled

- **WHEN** the loading configuration sets `dormant` to `False`
- **THEN** the application content SHALL remain at full vibrancy during boot
- **AND** no wake-up transition SHALL occur

### Requirement: Removal transition [REQ-LOADING-006]

- **Boundary**: `end-user`

When the first render completes, the loading element SHALL gain `data-wc-complete`, fade over `fade_out_ms` (default 250ms, subject to a valid authored `data-wc-fade`), and then be removed. The mount element SHALL carry `aria-busy="true"` during boot and lose it in that completion sequence.

#### Scenario: [EndUser] Fade-out before removal

- **WHEN** the first render completes
- **THEN** the loading element SHALL transition toward full transparency over the configured fade step
- **AND** the element SHALL be removed from the DOM only after that step

#### Scenario: [EndUser] aria-busy lifecycle

- **WHEN** a page with pre-rendered application content is booting
- **THEN** the mount element SHALL have `aria-busy="true"`
- **AND** after the first render completes, the attribute SHALL be removed

### Requirement: Theme-aware appearance [REQ-LOADING-007]

- **Boundary**: `end-user`

Default loading styles SHALL use `light-dark()` with `--color-*` theme tokens and an `html[data-theme='dark']` variant, falling back to `prefers-color-scheme` when no theme tokens apply. Loading colors SHALL be overridable through `--wc-*` custom properties.

#### Scenario: [EndUser] Dark theme applied

- **WHEN** the page is rendered with `data-theme="dark"`
- **THEN** the loading screen SHALL use its dark color variant

### Requirement: Accessibility of the loading screen [REQ-LOADING-008]

- **Boundary**: `end-user`

The default loading element SHALL carry `role="status"`, so stage-label text inside it forms a polite live region, while the sub-status line SHALL start `aria-hidden`. Under `prefers-reduced-motion: reduce`, spin, trickle, fade, and dormant transitions SHALL be disabled; the reveal step SHALL still apply and stage text SHALL remain available.

#### Scenario: [EndUser] Screen reader hears stage transitions

- **WHEN** a stage transition occurs
- **THEN** the new stage label SHALL be exposed through the `role="status"` polite live region

#### Scenario: [EndUser] Reduced motion

- **WHEN** the user prefers reduced motion
- **THEN** no spin, trickle, fade, or dormant transition animations SHALL play
- **AND** the current stage SHALL still be conveyed after the reveal step

### Requirement: Custom loading templates and toolkit contract [REQ-LOADING-009]

- **Boundary**: `api`

`template` SHALL accept `overlay`, `bar`, or `splash` presets, an HTML string, or a file resolved relative to the app package. A custom template SHALL contain exactly one `id="webcompy-loading"` or generation SHALL fail naming that ID. Present hooks `[data-wc-status]`, `[data-wc-substatus]`, `[data-wc-bar]`, `[data-wc-timeout]`, and `[data-wc-reload]` SHALL be driven.

#### Scenario: [API] Custom template replaces markup

- **WHEN** a developer configures a custom template containing `id="webcompy-loading"`, a `[data-wc-status]` element, a `[data-wc-bar]` element, and an authored `data-wc-fade`
- **THEN** the generated page SHALL contain the custom markup with the authored `data-wc-fade` preserved
- **AND** stage labels SHALL appear in `[data-wc-status]` during boot
- **AND** `[data-wc-bar]` SHALL receive `--wc-progress` as a fraction from 0 to 1 for use with `transform`
- **AND** `[data-wc-timeout]` SHALL be revealed by the stall watchdog and `[data-wc-reload]` click SHALL reload the page when those hooks are present

#### Scenario: [API] Template missing the required ID fails the build

- **WHEN** a custom template does not contain `id="webcompy-loading"`
- **THEN** HTML generation SHALL fail with an error identifying the missing contract element

#### Scenario: [API] Preset template by name

- **WHEN** `template` is set to `"splash"`
- **THEN** the generated page SHALL use the framework-provided splash preset markup

### Requirement: LoadingController error accessibility, reload action, and completion observer [REQ-LOADING-010]

- **Boundary**: `api`

`LoadingController` SHALL preserve the five standard stage messages, on error write the sub-status text and remove only that element's `aria-hidden`, bind `[data-wc-reload]` clicks to page reload, and on `data-wc-complete` stop its observer, timers, and reload listener.

#### Scenario: [API] Error state reveals substatus to assistive technology

- **WHEN** `showError(message)` is invoked after a runtime bootstrap failure
- **THEN** `[data-wc-substatus]` SHALL display the message with its `aria-hidden` attribute removed
- **AND** the loading root's `aria-hidden` semantics SHALL be unchanged
- **AND** a `[data-wc-timeout]` element containing `[data-wc-reload]` SHALL be unhidden

#### Scenario: [API] User clicks reload control on error screen

- **WHEN** a user clicks `[data-wc-reload]`
- **THEN** `window.location.reload()` SHALL be called

#### Scenario: [API] Loading screen dismisses when completion attribute is set

- **WHEN** the app sets `data-wc-complete` on the loading element
- **THEN** the controller SHALL dispose and the observer SHALL disconnect

### Requirement: Staged progress driven by direct-Pyodide loader stages [REQ-LOADING-011]

- **Boundary**: `api`

Direct Pyodide loader stage events SHALL drive `runtime_prepare`, `runtime_download`, `packages`, `runtime_ready`, and `app_start`, applying configured `messages` over the defaults and surfacing package-install sub-status lines during `packages`. `stages: False` SHALL disable labels and stage ceilings, and unknown `messages` keys SHALL fail configuration.

#### Scenario: [API] Stage label follows runtime download

- **WHEN** the Direct Pyodide loader enters the download stage
- **THEN** the status label SHALL display the default or configured label mapped to `runtime_download`

#### Scenario: [API] Localized stage labels

- **WHEN** the loading configuration provides `messages` with custom labels
- **THEN** the status label SHALL display the configured label for each stage instead of the default

#### Scenario: [API] Unknown message key rejected

- **WHEN** the loading configuration provides a `messages` entry whose key is not a known stage key
- **THEN** a configuration error SHALL be raised

#### Scenario: [API] Stages disabled

- **WHEN** the loading configuration sets `stages` to `False`
- **THEN** no status label SHALL be rendered
- **AND** no stage label transitions SHALL occur

### Requirement: Stall watchdog driven by direct-Pyodide boot activity [REQ-LOADING-012]

- **Boundary**: `end-user`

`timeout_seconds` (default 30; `0` disables) SHALL arm a stall watchdog at boot. Every loader stage event SHALL reset it, including with `stages: False`; on expiry without `data-wc-complete` it SHALL reveal `[data-wc-timeout]` with reload, and completion SHALL stop it.

#### Scenario: [EndUser] Stall message after prolonged silence

- **WHEN** no loader stage event arrives through the watchdog step during boot
- **THEN** a stall message SHALL be displayed along with a way to reload the page

#### Scenario: [EndUser] Watchdog reset by progress

- **WHEN** loader stage events keep arriving before each watchdog step
- **THEN** the stall message SHALL NOT appear

#### Scenario: [EndUser] Watchdog reset by runtime-ready signal

- **WHEN** the `runtime_ready` stage event is observed after the last progress event with `stages` disabled
- **THEN** the watchdog SHALL reset, and the stall message SHALL NOT appear unless no further boot activity occurs through a further watchdog step, and never after `data-wc-complete`

## REMOVED Requirements

### Requirement: Presentation modes

**Reason**: Refreshed in place with a Boundary declaration, a REQ-LOADING ID, and mode resolution stated as generated mode values.
**Migration**: See ADDED `REQ-LOADING-001` in this delta.

### Requirement: Grace period before loading chrome appears

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; the outcome is stated as before/after reveal-step staging.
**Migration**: See ADDED `REQ-LOADING-002` in this delta.

### Requirement: Progress bar reflects honest completion

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; the full-width point is corrected to the `data-wc-complete` state.
**Migration**: See ADDED `REQ-LOADING-003` in this delta.

### Requirement: Interaction policy during boot

**Reason**: Refreshed in place with a Boundary declaration, a REQ-LOADING ID, and verified current behavior.
**Migration**: See ADDED `REQ-LOADING-004` in this delta.

### Requirement: Dormant content treatment and wake-up transition

**Reason**: Refreshed in place with a Boundary declaration, a REQ-LOADING ID, and shortened dormant and wake-up contracts.
**Migration**: See ADDED `REQ-LOADING-005` in this delta.

### Requirement: Removal transition

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; fade precedence for a valid authored `data-wc-fade` is made explicit.
**Migration**: See ADDED `REQ-LOADING-006` in this delta.

### Requirement: Theme-aware appearance

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; theming is stated through observable tokens and the dark variant.
**Migration**: See ADDED `REQ-LOADING-007` in this delta.

### Requirement: Accessibility of the loading screen

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; the polite live region basis is corrected to the `role="status"` element.
**Migration**: See ADDED `REQ-LOADING-008` in this delta.

### Requirement: Custom loading templates and toolkit contract

**Reason**: Refreshed in place with a Boundary declaration, a REQ-LOADING ID, and shortened preset, file, hook, and authored-attribute contracts.
**Migration**: See ADDED `REQ-LOADING-009` in this delta.

### Requirement: LoadingController error accessibility, reload action, and completion observer

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; vague wording is removed and error-time timeout revelation is added.
**Migration**: See ADDED `REQ-LOADING-010` in this delta.

### Requirement: Staged progress driven by direct-Pyodide loader stages

**Reason**: Refreshed in place with a Boundary declaration and a REQ-LOADING ID; the legacy runtime term and host source reference are removed, and unknown-key rejection is stated at configuration.
**Migration**: See ADDED `REQ-LOADING-011` in this delta.

### Requirement: Stall watchdog driven by direct-Pyodide boot activity

**Reason**: Refreshed in place with a Boundary declaration, a REQ-LOADING ID, and watchdog timing stated as stage-event steps.
**Migration**: See ADDED `REQ-LOADING-012` in this delta.
