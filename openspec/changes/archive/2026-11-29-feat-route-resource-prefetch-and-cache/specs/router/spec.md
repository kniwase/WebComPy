# Spec Delta

## MODIFIED Requirements

### Requirement: RouterLink shall preload lazy routes on hover
`RouterLink` SHALL bind `mouseenter` and `focus` event handlers (via the `events` parameter, which uses `addEventListener`) that preload the target route resolved by path. `Router` SHALL provide `preload_route(path)` (and retain `_get_component_for_path(path)` returning the target `ComponentGenerator`), and `RouterPage` SHALL accept an optional `resources: Sequence[str]` field declaring package-relative resource paths required by that route level. When preloading a target path, the router SHALL invoke `_preload()` on any unresolved `LazyComponentGenerator` in the matched route chain and, when a browser `ResourcePort` and `AsyncSchedulerPort` are present in the active DI scope, schedule `ResourcePort.preload(resources)` asynchronously for the deduplicated resource paths declared across matched chain levels.

#### Scenario: Hovering over a RouterLink with a lazy route
- **WHEN** a user hovers over a `RouterLink` whose target component is a `LazyComponentGenerator`
- **THEN** `_preload()` SHALL be called on the `LazyComponentGenerator`
- **AND** the module SHALL begin importing in the background
- **AND** navigation to that route SHALL use the cached import if it has completed

#### Scenario: Hovering or focusing a RouterLink preloads declared route resources
- **WHEN** a user hovers (`mouseenter`) or focuses (`focus`) a `RouterLink` targeting a route whose `RouterPage` chain declares `resources=["documents/a.md"]`
- **THEN** `ResourcePort.preload(["documents/a.md"])` SHALL be scheduled asynchronously in the browser environment
- **AND** subsequently navigating to that route SHALL consume the preloaded resource from cache without waiting on a second network round trip

#### Scenario: Hovering over a RouterLink with an eager route
- **WHEN** a user hovers over a `RouterLink` whose target component is a regular `ComponentGenerator` with no declared `resources`
- **THEN** no additional module import or resource preload SHALL be performed
