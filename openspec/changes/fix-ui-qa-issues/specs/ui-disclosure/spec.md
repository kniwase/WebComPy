## MODIFIED Requirements

### Requirement: Disclosure/feedback components shall ship as headless/themed pairs per the foundation contract [REQ-UIDISC-009]

- **Boundary**: `api`

Each family component SHALL ship as a headless/themed pair (`webcompy.ui.headless`, `webcompy.ui.components`, with only themed re-exported at `webcompy.ui`). Themed styles SHALL consume tokens, pad Accordion triggers and inner content wrappers without disturbing collapse animation, and give Skeleton visible contrast across themes.

#### Scenario: [API] Themed variants consume tokens

- **WHEN** any themed component of this family renders
- **THEN** its default styles SHALL consume design tokens and be overridable through class pass-through
- **AND** themed Accordion SHALL pad triggers and inner content wrappers without padding the grid collapse container itself
- **AND** themed Skeleton SHALL use a contrast-preserving background with a token fallback
