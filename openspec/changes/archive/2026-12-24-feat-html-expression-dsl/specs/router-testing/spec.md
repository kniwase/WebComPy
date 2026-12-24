## ADDED Requirements

### Requirement: RouterLink subscript children verification [TEST-ROUTER-038]

- **Traces**: `REQ-ROUTER-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `RouterLink(to="/x")["Label"]`, mixed children, legacy `text=`, conflicting `text=` plus `[...]`, reactive `to` with `active_class`
- **Pass-Criteria**: Subscript `RouterLink` SHALL keep navigation, preload, and active reactivity, leave zero edges on the discarded intermediate, and reject conflicting `text=` plus `[...]` with `WebComPyRouterException`.

#### Scenario: Traced requirement 038 holds
- **WHEN** `RouterLink` is rendered with subscript children, legacy `text=`, both simultaneously, and reactive `to` with `active_class` (then unmounted)
- **THEN** valid forms SHALL render expected anchor children and navigation bindings, the discarded intermediate SHALL leave zero reactive subscriptions or callbacks (and unmount SHALL clear all remaining edges), and the conflicting form SHALL raise `WebComPyRouterException`
