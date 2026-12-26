## MODIFIED Requirements

### Requirement: append_style registration verification [TEST-APPSTYLE-001]

- **Traces**: `REQ-APPSTYLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `app.append_style` with `str`, `Computed[str]`, and `GlobalStyleSheet` subclass/instance, layer placement check
- **Pass-Criteria**: SHALL hold: `str` and `Computed[str]` emit unlayered `<style>` elements; `GlobalStyleSheet` emits rules wrapped in `@layer app`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `app.append_style` is called with all three accepted types
- **THEN** layer placement and emitted CSS text SHALL satisfy the pass criteria
