## ADDED Requirements

### Requirement: webcompy.ui.composables SHALL export lifecycle-safe UI composables [REQ-UICOMP-005]

- **Boundary**: `api`

`webcompy.ui.composables` SHALL export `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query`. Calling lifecycle composables outside component setup SHALL emit `UserWarning` and register no listener; async-setup failure or cancellation SHALL clean up registered listeners; `use_media_query` SHALL return `ReadonlySignal[bool]` backed by `MediaQueryPort`.

#### Scenario: [API] Composables enforce setup guards, async cleanup, and MediaQueryPort backing

- **WHEN** `use_outside_click` or `use_focus_trap` is called outside setup, inside a cancelled/failing async setup, or mounted normally, and `use_media_query` is called in SSR and browser contexts
- **THEN** outside-setup calls SHALL emit `UserWarning` without registering listeners, cancelled/failing async setups SHALL remove registered listeners, and `use_media_query` SHALL return `ReadonlySignal[bool]` backed by `MediaQueryPort`
