## ADDED Requirements

### Requirement: Analytics Workbench and Streaming Chat demos shall execute in isolated standard.html iframes [REQ-DEMOISO-017]

- **Boundary**: `contract`

The shared demo shell SHALL whitelist `ui_analytics_workbench` and `ui_streaming_chat` with no extra CDN packages. Both demos SHALL run entirely offline using local reactive state, synthetic data, and simulated token streaming without external API keys or backend endpoints.

#### Scenario: [Contract] Isolated iframes run comprehensive UI demos offline

- **WHEN** a user opens `/documents/examples/analytics-workbench` or `/documents/examples/streaming-chat`
- **THEN** the parent page SHALL embed `/_demos/standard.html?app=ui_analytics_workbench` or `/_demos/standard.html?app=ui_streaming_chat`
- **AND** both iframes SHALL execute interactively with zero extra packages and zero failed network requests
