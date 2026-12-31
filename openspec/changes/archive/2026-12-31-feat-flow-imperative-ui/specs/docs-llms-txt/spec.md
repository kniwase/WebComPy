## ADDED Requirements

### Requirement: LLM documentation bundles SHALL cover webcompy.flow idioms and guardrails within byte budgets [REQ-DOCSLLMS-009]

- **Boundary**: `api`

The LLM preamble and generated `llms.txt` / `llms-small.txt` / `llms-full.txt` bundles SHALL document `@define_flow_component()`, `FlowUI` control flows, double-decorator routing, and the no-rerun signal model while staying within enforced byte budgets and passing the LLM docs sync check.

#### Scenario: [API] LLM docs checker validates webcompy.flow preamble coverage and size budgets

- **WHEN** the LLM documentation sync checker runs against the updated preamble and bundles
- **THEN** `webcompy.flow` idioms SHALL be present and all bundle size and sync checks SHALL pass
