## MODIFIED Requirements

### Requirement: Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility [REQ-ROUTER-031]

- **Boundary**: `api`

Route decorators SHALL statically require setup functions taking one `ComponentContext[RouterContextT]` parameter bound to the typed router context class (`RouterContext` alias exported from `webcompy.router`; concrete typed classes created via `create_typed_route()`). `ComponentContext[None]`, `ComponentContext[int]`, and zero-argument functions SHALL fail type checking.

#### Scenario: [API] Static type contract accepts valid signatures and rejects invalid signatures

- **WHEN** a static type checker evaluates `ComponentContext[RouterContext]` functions, `create_typed_route()` components, and invalid functions (`ComponentContext[None]`, `ComponentContext[int]`, zero-arg `def bad()`) passed to `@router.page`, `@sub.layout`, or `@router.not_found`
- **THEN** valid signatures SHALL produce 0 type errors and each invalid signature SHALL produce at least 1 type error
