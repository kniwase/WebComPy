# Design: Boundary-Classes Batch 1 Authoring Format (PR 14-7)

## Formatting Rule

Each modified requirement preserves its exact heading, `[TEST-*]` ID, `Traces`, `Tier`, `Pass-Criteria`, and `Scenario` block verbatim, updating only `- **Boundary-Classes**:` to:

```markdown
- **Boundary-Classes**: `<boundary>`; <concrete class 1>, <concrete class 2>, ...
```

Concrete classes are derived directly from the traced `REQ-*` specification scenarios and `Pass-Criteria` (valid/invalid inputs, empty/zero/boundary cases, environment branches, error paths), avoiding prohibited vague words (`cleanly`, `properly`, `safely`, etc.) and private `_symbol` leaks.
