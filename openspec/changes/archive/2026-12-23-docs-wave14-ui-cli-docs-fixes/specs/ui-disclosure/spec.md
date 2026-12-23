# Delta for ui-disclosure

## MODIFIED Requirements

### Requirement: Disclosure/feedback components shall ship as headless/themed pairs per the foundation contract [REQ-UIDISC-009]

- **Boundary**: `api`

Each family component SHALL exist as a headless component under `webcompy.ui.headless` (behavior-only, `data-state`, class pass-through) and a themed component under `webcompy.ui.components` composing it with token-based defaults from the primitives stylesheet. Only themed components SHALL be re-exported at `webcompy.ui` top level, with identity equal to `webcompy.ui.components`.

#### Scenario: [API] Themed variants consume tokens

- **WHEN** any themed component of this family renders
- **THEN** its default styles SHALL consume design tokens and be overridable through class pass-through
