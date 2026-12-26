## RENAMED Requirements

- FROM: `### Requirement: Dual-surface lowercase factories and aliases verification [TEST-HTMLDSL-001]`
- TO: `### Requirement: Unified lowercase factories and aliases verification [TEST-HTMLDSL-001]`

## MODIFIED Requirements

### Requirement: Unified lowercase factories and aliases verification [TEST-HTMLDSL-001]

- **Traces**: `REQ-HTMLDSL-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: full catalog on `elements`, out-of-catalog names, no uppercase factories, lazy loading, removed `webcompy.html`/`elements.html`, aliases, `__all__`
- **Pass-Criteria**: Catalog tags SHALL expose lowercase factories on `elements`; removed modules SHALL raise `ModuleNotFoundError`; `__all__` SHALL list `del_`/`input_`/`map_`/`object_` only.

#### Scenario: Traced requirement 001 holds
- **WHEN** the lowercase catalog is enumerated against `HtmlTags` plus `br`, imported via `from webcompy import elements` and `from webcompy.elements import div`, tested for `ModuleNotFoundError` on `webcompy.html` and `webcompy.elements.html`, and rendered alongside aliases through server HTML serialization
- **THEN** catalog parity, module identity, and every serialized HTML string SHALL match the expected values with exact equality
- **AND** no uppercase factory and no out-of-catalog factory (`base`, `meta`, `script`) SHALL exist on `webcompy.elements`, importing `webcompy` alone in a fresh process SHALL NOT load `webcompy.elements`, and `__all__` SHALL contain `del_`, `input_`, `map_`, and `object_` while omitting `input`, `map`, and `object` (which remain callable module attributes)

### Requirement: Immutable call-and-subscript construction verification [TEST-HTMLDSL-002]

- **Traces**: `REQ-HTMLDSL-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `tag(**attrs)`, `tag[children]`, `tag(**attrs)[children]`, repeated `[...]` on a shared base `Element`, double subscripting, subscripting a `webcompy.elements.raw`-built `Element`
- **Pass-Criteria**: Shared base elements SHALL remain unmutated across subscript derivations, and subscripting a populated or raw dict-built element SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 002 holds
- **WHEN** a base `Element` is subscripted twice with distinct children, a populated `Element` is subscripted again, and `raw.DIV({})` is subscripted
- **THEN** the base element SHALL retain zero children, each derived element SHALL render only its own children, and both invalid subscripts SHALL raise `WebComPyException`

### Requirement: Declarative slot helper verification [TEST-HTMLDSL-009]

- **Traces**: `REQ-HTMLDSL-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: eager named, lazy named, and lazy default slots, unrendered lazy slot, subscripted lazy entry, non-callable generator, `SlotEntry` on each non-component child path
- **Pass-Criteria**: Valid slots SHALL project into `context.slots`, unrendered lazy generators SHALL have call count `0`, and invalid usages SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 009 holds
- **WHEN** eager and lazy `slot()` entries are passed to components, and a `SlotEntry` is placed inside a DSL element, a `raw.DIV` element, a component template root, and a dynamic-element generator
- **THEN** valid slots SHALL render expected content with lazy call count `0` when unused, and every invalid usage SHALL raise `WebComPyComponentException`

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: global and tag-specific attrs (`input_`/`a`/`button`/`img`/`select`) on `elements`, `EventHandler`, `elements.raw` (`TEXT`, `DIV`, dict helpers), negative `ref`/`on_click`
- **Pass-Criteria**: `pyright` SHALL report zero errors on positive and `elements.raw` fixtures (including `TEXT` with zero warnings) and errors on negative fixtures.

#### Scenario: Traced requirement 010 holds
- **WHEN** `pyright` runs against positive, raw `TEXT` and helper re-export, and negative static typing fixtures for `webcompy.elements` and `webcompy.elements.raw`
- **THEN** positive fixtures SHALL pass with zero errors, `webcompy.elements.raw` imports and `TEXT` calls SHALL pass with zero errors and zero `reportAttributeAccessIssue` warnings, and negative fixtures SHALL trigger type errors on every invalid call

### Requirement: Eager slot fresh materialization verification [TEST-HTMLDSL-012]

- **Traces**: `REQ-HTMLDSL-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: one-child and multi-child eager slots, eager slot with a nested DSL component, open/close/reopen receiver, eager slot with a `webcompy.elements.raw`-built element
- **Pass-Criteria**: Shapes SHALL match (child as-is, one `FragmentElement`), later requests SHALL yield new nodes with equal markup, and non-re-derivable content SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 012 holds
- **WHEN** eager slots of each shape are rendered by a receiver that toggles their region open, closed, and open again
- **THEN** node identities SHALL differ across requests while markup stays equal, and non-re-derivable content (`raw.DIV`) SHALL raise `WebComPyComponentException` on the second request
