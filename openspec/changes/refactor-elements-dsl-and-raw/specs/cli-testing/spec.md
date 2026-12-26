## MODIFIED Requirements

### Requirement: Scaffolded init project standard DSL verification [TEST-CLI-052]

- **Traces**: `REQ-CLI-052`
- **Tier**: `tier-1`
- **Boundary-Classes**: `init_project()` starter AST (`webcompy.elements` imports, zero `elements.raw` uppercase calls), SSR rendering of home, input, FizzBuzz, and 404 routes
- **Pass-Criteria**: Generated Python files SHALL import `webcompy.elements` with zero `elements.raw` uppercase calls, and all routes SHALL render valid HTML.

#### Scenario: Traced requirement 052 holds

- **WHEN** `init_project()` scaffolds a fresh project and its source AST and route rendering are verified
- **THEN** zero `webcompy.elements.raw` uppercase tag factory calls SHALL exist and all scaffolded routes SHALL render expected DOM output
