## ADDED Requirements

### Requirement: Lifecycle-safe UI composables verification [TEST-UICOMP-005]

- **Traces**: `REQ-UICOMP-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 4 signatures, `use_id` `transfer_id`+ordinal, outside-setup `UserWarning`, async cleanup, SSR `default`, `set_query`
- **Pass-Criteria**: SHALL export all 4 composables, derive `use_id` deterministically (no global counter), warn without listeners outside setup, clean up on async fail/cancel/unmount, seed SSR `default`, and track `set_query`.

#### Scenario: Traced requirement 005 holds

- **WHEN** all 4 composables are tested inside setup (incl. repeated `use_id` across two isolated renders), outside setup, during failing/cancelled async setup, in SSR, and under `FakeMediaQueryPort.set_query`
- **THEN** every stated pass criterion SHALL hold with exact equality
