# Spec Delta

## ADDED Requirements

### Requirement: MicroPython main-thread controller shall drive loading screen stages, watchdog, and wake-up in hybrid mode

When the MicroPython main-thread renderer (`webcompy._mpy_renderer`) manages `#webcompy-loading`, its Python loading controller SHALL preserve the full `#webcompy-loading` DOM, CSS, and accessibility contract without requiring an inline JavaScript loading controller: honoring the CSS `reveal_delay_ms` grace period (default `350ms`), driving the five stage keys (`runtime_prepare`, `runtime_download`, `packages`, `runtime_ready`, `app_start`) and localized `messages` across `[data-wc-status]`, `[data-wc-substatus]`, and `[data-wc-bar]` (`--wc-progress` trickle suppressed under `prefers-reduced-motion: reduce`), running a MicroPython-safe `timeout_seconds` stall watchdog revealing `[data-wc-timeout]` and wiring `[data-wc-reload]`, and executing the `fade_out_ms` fade-out and `wc-booting` -> `wc-waking` wake-up transition once Phase 2 `hydrated` and Event Replay finish.

#### Scenario: Fast hybrid boot within grace period and staged progress during Pyodide App Worker startup
- **WHEN** MicroPython attaches to `#webcompy-loading` while the Pyodide App Worker boots in the background
- **THEN** `[data-wc-status]` and `[data-wc-bar]` SHALL advance through the configured stage ceilings as App Worker boot milestones arrive (remaining invisible if Phase 2 hydration completes within `reveal_delay_ms`), reset the stall watchdog on activity, and fade out and remove `#webcompy-loading` while clearing `aria-busy` and `inert` upon Phase 2 completion
