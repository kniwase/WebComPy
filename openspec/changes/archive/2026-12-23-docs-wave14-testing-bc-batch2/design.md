# Design: Boundary-Classes Batch 2 Authoring Format (PR 14-8)

## Formatting Rule

Each modified requirement preserves its exact heading, `[TEST-*]` ID, `Traces`, `Tier`, `Pass-Criteria`, and `Scenario` block verbatim from `openspec/specs/<cap>/spec.md`, updating only `- **Boundary-Classes**:` to:

```markdown
- **Boundary-Classes**: `<boundary>`; <concrete class 1>, <concrete class 2>, ...
```

Concrete classes are derived from the traced `REQ-*` scenarios and `Pass-Criteria` (2–5 concrete boundary/equivalence classes), avoiding vague words and private `_symbol` leaks. `router-testing/spec.md` `## Purpose` is refreshed directly in `openspec/specs/` during Stage 1 because OpenSpec ignores `## Purpose` in deltas for existing capabilities.
