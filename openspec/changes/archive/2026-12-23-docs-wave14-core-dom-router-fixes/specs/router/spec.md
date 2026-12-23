# Delta for router

## REMOVED Requirements

### Requirement: ComponentGenerator private attributes shall use single-underscore naming [REQ-ROUTER-019]
**Reason**: Internal attribute-naming refactor invariant (`_name`, `_id`, etc.) duplicated by `INV-ARCH-015` (`architecture-invariants/spec.md`), not router behavior.
**Migration**: Covered by `INV-ARCH-015` in `openspec/specs/architecture-invariants/spec.md`.

### Requirement: Location class removed [REQ-ROUTER-021]
**Reason**: Historical migration note for a removed `Location` class; active `HistoryPort` contract is specified in `REQ-ROUTER-020` and `port-abstraction/spec.md`.
**Migration**: Use `HistoryPort` per `REQ-ROUTER-020`.

### Requirement: _browser/ directory removed [REQ-ROUTER-022]
**Reason**: Historical migration note containing a private directory leak (`_browser/`) and falsely claiming no browser directory exists (`webcompy/ports/_browser/` exists).
**Migration**: Port abstraction contracts live in `port-abstraction/spec.md`.

## MODIFIED Requirements

### Requirement: RouterPage shall support nested children [REQ-ROUTER-004]

- **Boundary**: `api`

Route page dictionaries (`RouterPage` TypedDict shape, not exported from `webcompy.router`) SHALL accept recursive `children`. Child paths SHALL join under the parent path; a child with `""` SHALL be the index route for the parent path. A page with `children` SHALL NOT render as a leaf; without an index child, the parent path SHALL use the router default.

#### Scenario: [API] Joined paths

- **WHEN** a page `{path: "/docs", component: DocsLayout, children: [{path: "/guide", component: GuidePage}]}` is defined and the URL is `/docs/guide`
- **THEN** the match chain SHALL be `[DocsLayout, GuidePage]`

#### Scenario: [API] Index route

- **WHEN** `/docs` has an index child `{path: "", component: DocsIndex}` and the URL is `/docs`
- **THEN** the match chain SHALL be `[DocsLayout, DocsIndex]`

#### Scenario: [API] Bare parent without index falls to default

- **WHEN** `/docs` has children but no `""` index child and the URL is exactly `/docs`
- **THEN** the router-level default SHALL be rendered

#### Scenario: [API] Flat routes unchanged

- **WHEN** pages are defined without `children`
- **THEN** matching, rendering, and context SHALL equal single-level chain behavior

### Requirement: Strict `ComponentContext[TypedRouterContext]` Typing and `ComponentGenerator` Invariance Compatibility [REQ-ROUTER-031]

- **Boundary**: `api`

Route decorators SHALL statically require setup functions taking one `ComponentContext[RouterContextT]` parameter bound to the typed router context class (`RouterContext` alias exported from `webcompy.router`; concrete typed classes created via `create_typed_route()`). `ComponentContext[None]`, `ComponentContext[int]`, and zero-argument functions SHALL fail type checking.

#### Scenario: [API] Static type contract accepts valid signatures and rejects invalid signatures

- **WHEN** `pyright` checks `ComponentContext[RouterContext]` functions, `create_typed_route()` components, and invalid functions (`ComponentContext[None]`, `ComponentContext[int]`, zero-arg `def bad()`) passed to `@router.page`, `@sub.layout`, or `@router.not_found`
- **THEN** valid signatures SHALL produce 0 type errors and each invalid signature SHALL produce at least 1 type error

### Requirement: Path-Derived Custom Element Naming and Cross-Module Function Name Isolation [REQ-ROUTER-032]

- **Boundary**: `api`

Without `custom_element_name`, decorators SHALL derive the name from the effective path: slashes become hyphens, braces strip, underscores and camelCase become hyphens, and text lowercases. Paths starting with a non-alphabetic character SHALL receive a `page-` prefix instead of a `-page` (or `-layout`) suffix; others SHALL append `-page` (or `-layout`). Collisions SHALL raise.

#### Scenario: [API] Root and nested static paths derive page names

- **WHEN** pages are registered at `"/"` and `"/user/status"` without `custom_element_name`
- **THEN** the names SHALL be `"home-page"` and `"user-status-page"` respectively

#### Scenario: [API] Two modules define `def index` under different prefixes without collision

- **WHEN** `SubRouter(prefix="/docs")` and `SubRouter(prefix="/blog")` each decorate `def index(context: ComponentContext[RouterContext])` with `@sub.page("")`
- **THEN** they SHALL register as `"docs-page"` and `"blog-page"` with no duplicate component name error

#### Scenario: [API] Numeric-leading and dynamic paths derive valid tags

- **WHEN** `@router.page("/2026/news")` and `@router.page("/users/{user_id}")` are registered without `custom_element_name`
- **THEN** their custom element names SHALL be `"page-2026-news"` and `"users-user-id-page"`

#### Scenario: [API] Layout and not-found defaults derive fixed names

- **WHEN** a layout is registered under prefix `"/documents"` and under an empty prefix, and a not-found handler is registered
- **THEN** the names SHALL be `"documents-layout"`, `"root-layout"`, and `"not-found-page"` respectively
