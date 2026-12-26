## MODIFIED Requirements

### Requirement: Scoped CSS injection verification [TEST-APP-006]

- **Traces**: `REQ-APP-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `<style data-webcompy-css>` rule uniqueness, utility hidden rule, lazy-resolved single rule injection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each referenced `webcompy.css` rule appears once in `<style data-webcompy-css>` with zero `data-webcompy-cid` elements, the utility hidden rule is active, and lazy resolution appends new rules without duplication.

#### Scenario: Traced requirement 006 holds

- **WHEN** two components define `webcompy.css` styles and a lazy component resolves during navigation
- **THEN** `<style data-webcompy-css>` rule texts SHALL match the referenced styles without duplication
