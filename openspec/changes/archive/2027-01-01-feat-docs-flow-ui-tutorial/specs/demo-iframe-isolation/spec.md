# Demo IFrame Isolation Delta

## ADDED Requirements

### Requirement: Flow UI tutorial step demos shall execute in isolated standard.html iframes [REQ-DEMOISO-019]

- **Boundary**: `contract`

The shared demo shell SHALL whitelist `flow_tutorial/step1`, `flow_tutorial/step2`, `flow_tutorial/step3`, and `flow_tutorial/step4` with no extra CDN packages. Each step demo SHALL run offline inside an isolated iframe using local synthetic datasets and reactive signals with zero external network requests.

#### Scenario: [Contract] Isolated iframes run all four Flow UI tutorial demos offline

- **WHEN** a user opens any `/documents/guides/flow-*` tutorial page
- **THEN** the parent page SHALL embed `/_demos/standard.html?app=flow_tutorial/step{1..4}` for that step
- **AND** the iframe SHALL execute interactively with zero extra packages and zero failed network requests
