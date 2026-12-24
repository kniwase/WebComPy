## ADDED Requirements

### Requirement: RouterLink subscript children verification [TEST-ROUTER-038]

- **Traces**: `REQ-ROUTER-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `RouterLink(to="/x")["Label"]`, mixed element and signal children `[span["Icon"], signal_text]`, legacy `text=["Label"]`, conflicting `text=["A"]` plus `["B"]`
- **Pass-Criteria**: Subscript `RouterLink` SHALL keep click navigation, preload triggers, and `active_class`/`aria-current` reactivity with arbitrary children, and non-empty `text=` plus `[...]` SHALL raise `WebComPyRouterException`.

#### Scenario: Traced requirement 038 holds
- **WHEN** `RouterLink` is rendered with subscript children, legacy `text=`, and both simultaneously
- **THEN** valid forms SHALL render expected anchor children and navigation bindings, and the conflicting form SHALL raise `WebComPyRouterException`
