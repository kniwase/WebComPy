## MODIFIED Requirements

### Requirement: Disclosure/feedback components shall ship as headless/themed pairs per the foundation contract [REQ-UIDISC-009]

- **Boundary**: `api`

Each family component SHALL exist in `webcompy.ui.headless` (behavior-only, `data-state`, class pass-through) and `webcompy.ui.components` composing it with primitives-stylesheet token defaults (Accordion trigger/inner-content padding keeping collapse animation; visible Skeleton contrast across themes). Only themed exports SHALL appear at `webcompy.ui`, equal to `webcompy.ui.components`.

#### Scenario: [API] Themed variants consume tokens

- **WHEN** any themed component of this family renders
- **THEN** its default styles SHALL consume design tokens and be overridable through class pass-through
- **AND** themed Accordion SHALL pad triggers and inner content wrappers without padding the grid collapse container itself
- **AND** themed Skeleton SHALL use a contrast-preserving background with a token fallback
