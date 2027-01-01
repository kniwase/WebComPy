## MODIFIED Requirements

### Requirement: precache enumeration verification [TEST-PWA-004]

- **Traces**: `REQ-PWA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; auto set with hashed runtime/UI/static CSS, none fallback, CDN 5 core+lock opt-in, size warnings, none+runtime error
- **Pass-Criteria**: SHALL hold: `"auto"` includes fixture paths plus hashed `_webcompy-runtime/*.js`, `_webcompy-ui/*.css`, and `_webcompy-static/**/*.css`; `"none"` keeps only fallback.

#### Scenario: Traced requirement 004 holds

- **WHEN** precache lists are built under `"auto"`, `"none"`, local and CDN opt-in
- **THEN** every stated pass criterion SHALL hold with exact set equality
- **AND** CDN opt-in equals the 5 core URLs (+distinct lock URL); local warns size, CDN not-guaranteed; `"none"`+runtime raises.
