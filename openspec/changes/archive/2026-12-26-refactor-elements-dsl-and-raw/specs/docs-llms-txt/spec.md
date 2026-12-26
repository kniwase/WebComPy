## MODIFIED Requirements

### Requirement: LLM documentation bundles shall include canonical HTML DSL and reactive_view patterns within size budgets [REQ-DOCSLLMS-008]

- **Boundary**: `api`

`llms.txt`, `llms-small.txt`, and `llms-full.txt` SHALL include canonical examples of `webcompy.elements` (`tag(**attrs)[children]`), `slot()`, zero-argument/keyword component calls, and `with reactive_view:` blocks imported from `webcompy.reactive_view` (including decoration-time grammar rules) while remaining within their enforced character budgets.

#### Scenario: [API] Validating LLM documentation after HTML DSL and reactive_view additions

- **WHEN** the LLM documentation validation check runs against the generated `llms*.txt` outputs
- **THEN** all three bundles SHALL contain `webcompy.elements` and `reactive_view` usage rules and pass every budget and link validation check
