## MODIFIED Requirements

### Requirement: `@page`, `add_page`, and `add_lazy_page` Registration Contract [REQ-ROUTER-030]

- **Boundary**: `api`

`Router` and `SubRouter` SHALL provide `page`, `add_page`, and `add_lazy_page`. `page`/`add_page` SHALL accept a raw sync/async setup function (forwarding `custom_element_name`, `display`, and static `cls` to `define_component`) or an existing `ComponentGenerator` without double-wrapping. Passing `custom_element_name`, `display`, or `cls` with a pre-decorated generator SHALL raise `WebComPyRouterException`.

#### Scenario: [API] Raw function decorated with `@router.page` returns a usable ComponentGenerator

- **WHEN** a raw sync or async function `home(context: ComponentContext[RouterContext])` is decorated with `@router.page("/", cls=PageStyles.root)` and `@router.page("/bad", cls=Signal("x"))`
- **THEN** the returned object SHALL be a `ComponentGenerator` registered under `"/"`, applying `PageStyles.root` to its custom-element host wrapper when rendered via `RouterView`, and reactive `Signal` `cls` SHALL raise `TypeError`

#### Scenario: [API] Pre-decorated ComponentGenerator passed with conflicting element options fails closed

- **WHEN** a `ComponentGenerator` created via `@define_component(custom_element_name="custom-home")` is passed to `@router.page("/", custom_element_name="other-home")`, `@router.page("/", display="block")`, or `@router.page("/", cls="extra")`
- **THEN** registration SHALL raise `WebComPyRouterException` without registering the route

#### Scenario: [API] Lazy page registered via `add_lazy_page`

- **WHEN** `sub.add_lazy_page("/heavy", "myapp.pages.heavy:HeavyPage", __file__, resources=["data.json"])` is called and `sub` is included on `router`
- **THEN** the compiled route SHALL store a lazy `ComponentGenerator` supporting `router.preload_lazy_routes()` and hover preloading

### Requirement: `SubRouter` Two-Mode Expansion (`layout` Nested vs Flat Prefix) [REQ-ROUTER-033]

- **Boundary**: `api`

`SubRouter` (`webcompy.router`) SHALL support `@sub.layout` in bare and parameterized (`custom_element_name`, `display`, `cls`) forms (raising `WebComPyRouterException` if options accompany a pre-decorated generator) and expand per the table.

| `layout` | Mode | Result |
| :--- | :--- | :--- |
| set | Nested | Parent page at prefix with `children` |
| `None` | Flat | Child paths prefixed as flat pages |

#### Scenario: [API] SubRouter with layout produces nested RouterView chain

- **WHEN** `docs = SubRouter(prefix="/docs")` defines `@docs.layout(cls="docs-shell")` and `@docs.page("/{slug}")`, included via `router.include_router(docs)`
- **THEN** navigating to `"/docs/intro"` SHALL match a 2-level chain `[DocsLayout, ArticlePage]` preserving `DocsLayout` (with host wrapper class `"docs-shell"`) across sibling navigations

#### Scenario: [API] SubRouter without layout expands flat prefixed routes

- **WHEN** `api = SubRouter(prefix="/v1")` defines `@api.page("/users")` with no layout, included via `router.include_router(api)`
- **THEN** navigating to `"/v1/users"` SHALL match a 1-level chain `[UsersPage]` at `"/v1/users"`

### Requirement: `@router.not_found` Fallback Registration [REQ-ROUTER-035]

- **Boundary**: `api`

`Router.not_found` SHALL support bare and parameterized (`custom_element_name`, `display`, `cls`) decorator forms, raise `WebComPyRouterException` if element options accompany a pre-decorated `ComponentGenerator`, return the generator without double-wrapping, and default the custom element name to `"not-found-page"`.

#### Scenario: [API] Bare and parameterized `@router.not_found` render on unmatched paths

- **WHEN** `@router.not_found` or `@router.not_found(cls="missing-shell")` decorates `def missing(context: ComponentContext[RouterContext])`
- **THEN** the component SHALL receive custom element name `"not-found-page"`, apply `"missing-shell"` to its host wrapper when configured, and render on unmatched paths

## ADDED Requirements

### Requirement: RouterLink SHALL accept rich cls styling preserved across subscript children and active states [REQ-ROUTER-040]

- **Boundary**: `api`

`RouterLink` SHALL accept optional `cls: ClassValue = None` supporting static and reactive `ClassValue` (`str`, `CssClass`, `SignalBase[str]`, nested sequences, dicts), preserve `cls` across `[...]` subscripting with zero consumer edges on discarded intermediates, order `cls` tokens ahead of `active_class`, register `CssClass` rules in `RenderContext`, and raise `TypeError` if combined with `"class"` in `attrs`.

#### Scenario: [API] RouterLink composes rich cls with active_class and rejects attrs class collision

- **WHEN** `RouterLink(to="/docs", cls=[LinkStyles.base, {"pinned": pin_sig}], active_class="is-active")["Docs"]` renders on `"/docs"`, `pin_sig` toggles, and `RouterLink(to="/docs", cls="a", attrs={"class": "b"})` is evaluated
- **THEN** the rendered `<a>` SHALL carry `LinkStyles.base`, reactive `"pinned"`, and `"is-active"` in order while registering `LinkStyles.base` in `RenderContext`, leave zero consumer edges on discarded intermediates or unmount, and raise `TypeError` on `cls` + `attrs["class"]`
