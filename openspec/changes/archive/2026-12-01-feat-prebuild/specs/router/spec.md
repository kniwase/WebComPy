# Spec Delta

## ADDED Requirements

### Requirement: RouterPage shall support per-route prerender overrides with nested inheritance

`RouterPage` SHALL accept an optional `prerender: bool` field overriding the global build-time `prerender` setting for that route branch. `Router` SHALL validate that any provided `prerender` value is strictly a `bool` (`isinstance(value, bool)`), raising `WebComPyRouterException` otherwise. For nested route chains, `Router` SHALL resolve the effective per-route override by walking the matched chain from outermost ancestor to leaf node and selecting the last (innermost) explicit boolean value. When no node in a chain specifies `prerender`, the route's effective override SHALL be `None` (deferring to build configuration).

#### Scenario: Non-boolean prerender field fails at Router construction
- **WHEN** a `RouterPage` passes a non-boolean `prerender` value such as `"static"` or `1` (note: in Python `1` is not a `bool`, whereas `True`/`False` are valid booleans)
- **THEN** `Router` initialization SHALL raise `WebComPyRouterException`

#### Scenario: Nested routes inherit ancestor prerender override unless overridden by a child
- **WHEN** a parent route `/admin` sets `prerender=False` and has child routes `""` (no `prerender` key) and `"/help"` (`prerender=True`)
- **THEN** `/admin` SHALL resolve an effective override of `False`
- **AND** `/admin/help` SHALL resolve an effective override of `True`
