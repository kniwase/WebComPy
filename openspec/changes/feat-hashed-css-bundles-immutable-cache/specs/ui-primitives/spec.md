## MODIFIED Requirements

### Requirement: Themed primitive styles shall ship through the existing stylesheet cascade [REQ-UIPRIM-005]

- **Boundary**: `end-user`

Themed primitive styles SHALL be bundled into the hashed framework UI stylesheet (`/_webcompy-ui/index.<hash>.css`) within the existing `@layer` ordering. Unlayered user CSS SHALL override themed defaults without specificity escalation. The hashed stylesheet SHALL be linked wherever the framework injects its UI stylesheet.

#### Scenario: [EndUser] Primitive styles are present in served pages

- **WHEN** an application using themed primitives is served or generated
- **THEN** the document head SHALL include the hashed framework UI stylesheet (`/_webcompy-ui/index.<hash>.css`) containing the primitive rules inside the components layer
