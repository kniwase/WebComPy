## ADDED Requirements

### Requirement: Lifecycle-safe UI composables verification [TEST-UICOMP-005]

- **Traces**: `REQ-UICOMP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `use_id`, `use_outside_click`, `use_focus_trap`, `use_media_query` exports, outside-setup `UserWarning` with zero listeners, async-setup error/cancel cleanup, `MediaQueryPort` `ReadonlySignal[bool]`
- **Pass-Criteria**: SHALL hold: all 4 composables import from `webcompy.ui.composables`, outside-setup warns without listeners, async error/cancel cleans up, and `use_media_query` returns `ReadonlySignal[bool]`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` are tested inside setup, outside setup, during failing/cancelled async setup, and under `FakeMediaQueryPort`
- **THEN** every stated pass criterion SHALL hold with exact equality
