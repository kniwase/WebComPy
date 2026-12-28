## MODIFIED Requirements

### Requirement: page registration contract verification [TEST-ROUTER-030]

- **Traces**: `REQ-ROUTER-030`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; raw sync/async with static/reactive `cls`, pre-decorated, conflicting options, lazy page
- **Pass-Criteria**: SHALL return `ComponentGenerator` applying `cls` to host wrapper; reject `Signal` `cls` (`TypeError`); keep pre-decorated identical; raise `WebComPyRouterException` on conflict; preload lazy pages.

#### Scenario: Traced requirement 030 holds

- **WHEN** raw (with static, reactive `Signal`, and omitted `cls`), pre-decorated, conflicting, and lazy registrations run on both `Router` and `SubRouter`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: sub-router two-mode expansion verification [TEST-ROUTER-033]

- **Traces**: `REQ-ROUTER-033`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; bare layout, parameterized layout (`cls`), pre-decorated conflict, layout-less flat group
- **Pass-Criteria**: SHALL hold: layout group compiles to 2-level chain applying `cls`; flat group compiles to 1-level chains; pre-decorated layout with options raises `WebComPyRouterException`.

#### Scenario: Traced requirement 033 holds

- **WHEN** bare, parameterized (`cls`), conflicting pre-decorated, and flat `SubRouter` groups are evaluated and included on a router
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: not-found fallback registration verification [TEST-ROUTER-035]

- **Traces**: `REQ-ROUTER-035`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; bare decorator, parameterized (`custom_element_name`/`display`/`cls`), pre-decorated conflict
- **Pass-Criteria**: SHALL hold: unmatched paths render fallback with `cls`; default tag is `"not-found-page"`; pre-decorated with options raises `WebComPyRouterException`.

#### Scenario: Traced requirement 035 holds

- **WHEN** navigation targets an unmatched path under bare, parameterized (`cls` and explicit name), and conflicting pre-decorated fallback registrations
- **THEN** every stated pass criterion SHALL hold with exact value equality

## ADDED Requirements

### Requirement: RouterLink rich cls styling verification [TEST-ROUTER-040]

- **Traces**: `REQ-ROUTER-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static/`CssClass`/reactive `cls`, order before `active_class`, `RenderContext` collection, `[...]` zero leaked edges, `cls`+`attrs["class"]` `TypeError`
- **Pass-Criteria**: SHALL hold: `cls` precedes `active_class` and updates reactively; `CssClass` registers; discarded/unmounted links hold zero edges; `attrs["class"]` collision raises `TypeError`.

#### Scenario: Traced requirement 040 holds

- **WHEN** `RouterLink` renders across static, `CssClass`, and reactive `ClassValue` inputs with `active_class` and `[...]` children, unmounts, and tests `cls` + `attrs={"class": ...}`
- **THEN** class ordering, reactive updates, `RenderContext` registration, zero consumer leaks, and `TypeError` collision rejection SHALL hold
