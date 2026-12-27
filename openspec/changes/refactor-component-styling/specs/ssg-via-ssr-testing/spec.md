## MODIFIED Requirements

### Requirement: route-order-independent generation verification [TEST-SSG-013]

- **Traces**: `REQ-SSG-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; route order byte identity, lazy-layout `<style data-webcompy-css>` rules, per-route resource isolation
- **Pass-Criteria**: SHALL hold: per-route HTML is byte-identical across forward, reversed, and subset orders, lazy-layout CSS rules appear in every order, and routes stay isolated.

#### Scenario: Traced requirement 013 holds

- **WHEN** the same multi-route fixture site is generated in opposite orders and the lazy-layout site is generated with its page in each position
- **THEN** every per-route HTML value SHALL equal its counterpart byte-for-byte, `<style data-webcompy-css>` rules from the lazy layout SHALL appear on its pages in every order, and payload resource keys SHALL equal exactly the owning route's resources

### Requirement: single-file scoped-CSS insertion verification [TEST-SSG-016]

- **Traces**: `REQ-SSG-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; single-file `webcompy.css` build succeeds, `<style data-webcompy-css>` placement, no external stylesheet link
- **Pass-Criteria**: SHALL hold: single-file generation of a `webcompy.css`-styled app completes without error, placing `<style data-webcompy-css>` right after `<style data-webcompy-index-css>...</style>`.

#### Scenario: Traced requirement 016 holds

- **WHEN** an app with `webcompy.css`-styled components is generated in single-file mode
- **THEN** the output SHALL contain `<style data-webcompy-css>` at the exact position after `<style data-webcompy-index-css>...</style>`, SHALL NOT emit an external stylesheet link, and SHALL NOT raise `AssertionError`
