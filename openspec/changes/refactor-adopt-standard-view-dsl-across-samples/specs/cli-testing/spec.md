## ADDED Requirements

### Requirement: Scaffolded init project standard DSL verification [TEST-CLI-052]

- **Traces**: `REQ-CLI-052`
- **Tier**: `tier-1`
- **Boundary-Classes**: AST of `init_project()` starter components (`webcompy.html` imports, zero uppercase `html.<TAG>` calls), SSR/TestRenderer execution of home, input, FizzBuzz, and 404 routes
- **Pass-Criteria**: AST inspection of all generated starter Python files SHALL find zero uppercase `html` tag factory calls, and rendering every scaffolded route SHALL produce valid HTML and reactive state transitions.

#### Scenario: Traced requirement 052 holds
- **WHEN** `init_project()` scaffolds a fresh project and its source AST and route rendering are verified
- **THEN** zero uppercase `html` tag factory calls SHALL exist and all scaffolded routes SHALL render expected DOM output
