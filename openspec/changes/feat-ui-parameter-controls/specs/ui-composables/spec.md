## ADDED Requirements

### Requirement: webcompy.ui.composables SHALL export lifecycle-safe UI composables [REQ-UICOMP-005]

- **Boundary**: `api`

`webcompy.ui.composables` SHALL export `use_id(prefix="wc") -> str` (hydration-stable from `transfer_id` + per-component/context ordinal, no global counter), `use_outside_click(ref, handler, *, enabled=True)`, `use_focus_trap(ref, *, enabled=True)`, and `use_media_query(query, *, default=False) -> ReadonlySignal[bool]`. Outside setup warns (`UserWarning`, no listeners); async failure/cancel cleans up; SSR skips listeners and seeds `default`.

#### Scenario: [API] Composables enforce setup guards, async cleanup, SSR fallback, and MediaQueryPort backing

- **WHEN** `use_outside_click` or `use_focus_trap` runs outside setup, in failing/cancelled async setup, or in SSR, `use_id` runs multiple times in one component, and `use_media_query("(max-width: 640px)", default=True)` runs under `FakeMediaQueryPort` and SSR
- **THEN** outside-setup calls SHALL emit `UserWarning` without listeners, async failure/cancel SHALL tear down listeners, `use_id` SHALL return deterministic prefixed ids derived from `transfer_id` and call ordinal (zero module-level counter), and `use_media_query` SHALL return `ReadonlySignal[bool]` tracking `MediaQueryPort.subscribe` (returning `default` in SSR)
