# Delta for app-config-testing

## MODIFIED Requirements

### Requirement: serve_all_deps bundling verification [TEST-CONFIG-014]
- **Traces**: `REQ-CONFIG-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `True` the pure-Python CDN package is in the wheel file set; with `False` it is absent from the wheel and present as a plain name in `#wc-manifest.pyodide.packages`.

#### Scenario: Traced requirement 014 holds
- **WHEN** wheel contents and package names are inspected for both flag values against a fixture CDN package
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: bootstrap ports verification [TEST-CONFIG-022]
- **Traces**: `REQ-CONFIG-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebComPyApp.__init__` leaves ports unprovisioned, while `create_render_context()` provisions browser or server port classes per environment so `inject()` succeeds during root rendering.

#### Scenario: Traced requirement 022 holds
- **WHEN** apps are constructed and render contexts are created under browser and server fakes whose root component injects all four ports
- **THEN** every stated pass criterion SHALL hold with exact value equality
