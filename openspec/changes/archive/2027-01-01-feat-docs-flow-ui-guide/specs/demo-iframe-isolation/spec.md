# Demo IFrame Isolation Delta

## ADDED Requirements

### Requirement: Basic Usage Flow UI demo shall execute in an isolated standard.html iframe [REQ-DEMOISO-018]

- **Boundary**: `contract`

The shared demo shell SHALL whitelist `basic_flow_ui` with no extra CDN packages. The demo SHALL run offline inside an isolated iframe using `webcompy.flow`, `ui.mount()` with a standard `@define_component()`, and local reactive signals with zero external network requests.

#### Scenario: [Contract] Isolated iframe runs Basic Usage Flow UI demo offline

- **WHEN** a user opens `/documents/basic/flow-ui`
- **THEN** the parent page SHALL embed `/_demos/standard.html?app=basic_flow_ui`
- **AND** the iframe SHALL execute interactively with zero extra packages and zero failed network requests
