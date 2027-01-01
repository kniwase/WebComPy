## MODIFIED Requirements

### Requirement: Primitive stylesheet delivery verification [TEST-UIPRIM-005]

- **Traces**: `REQ-UIPRIM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; primitives rules bundled into hashed `index.<hash>.css`, components-layer placement, hashed stylesheet link in served and generated document heads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the bundled UI stylesheet contains the primitive rules inside the components layer with no `@import url(`; generated head HTML links `/_webcompy-ui/index.<hash>.css`.

#### Scenario: Traced requirement 005 holds

- **WHEN** the bundled UI stylesheet bytes are read and head HTML is generated in-process for a themed-primitives application
- **THEN** every stated pass criterion SHALL hold with exact value equality
