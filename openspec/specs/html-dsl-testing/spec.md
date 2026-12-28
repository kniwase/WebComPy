# html-dsl-testing Specification

## Purpose

Verification specification for `html-dsl`: traces every `REQ-HTMLDSL-*` requirement 1-to-1 to deterministic, environment-independent pass criteria across unit, acceptance, and browser test tiers.

## Requirements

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

### Requirement: Void element factory and bare placement verification [TEST-HTMLDSL-003]

- **Traces**: `REQ-HTMLDSL-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: each of the 11 void factories placed bare, called void factories, subscripted void factories and elements, void set versus serializer void set
- **Pass-Criteria**: The void factory set SHALL equal the serializer void set intersected with the catalog, bare factories SHALL render void nodes, and any void `[...]` SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 003 holds
- **WHEN** every void factory is rendered bare inside a parent, `img(src=...)`, `input_(type=...)`, and `param(name=...)` are rendered, void factories and elements are subscripted, and the void factory set is compared against the serializer void set
- **THEN** valid trees SHALL serialize void tags without closing tags, set equality SHALL hold, and void subscript attempts SHALL raise `WebComPyException`

### Requirement: Keyword attribute normalization and collision verification [TEST-HTMLDSL-004]

- **Traces**: `REQ-HTMLDSL-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `cls`, `class_`, `for_`, trailing-underscore keywords, multi-segment `aria_*`/`data_*` keywords, `attrs={...}` passthrough, `cls`+`class_` conflict, keyword+`attrs` collision
- **Pass-Criteria**: Normalized attribute mappings SHALL match exact HTML attribute names, and any simultaneous `cls`+`class_` or duplicate effective attribute name SHALL raise `TypeError`.

#### Scenario: Traced requirement 004 holds
- **WHEN** elements are constructed with normalized keywords, `attrs` mappings, and colliding attribute keys
- **THEN** non-colliding calls SHALL produce exact expected attribute dictionaries and colliding calls SHALL raise `TypeError`

### Requirement: Rich class composition verification [TEST-HTMLDSL-005]

- **Traces**: `REQ-HTMLDSL-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; recursive `list`/`tuple`/`dict`, `CssClass` token merging, `None`/`False`/blank omission, empty `class` omission, deduplication, reactive DOM updates
- **Pass-Criteria**: Static nested `ClassValue` SHALL fold once with zero signal edges, duplicates appear once first-seen, all-empty inputs omit `class`, and reactive `cls` tracks DOM mutations.

#### Scenario: Traced requirement 005 holds

- **WHEN** static, `CssClass`, all-empty, and signal-backed nested `cls` trees mount, hydrate, and toggle
- **THEN** static folding, deduplicated token order, empty `class` omission, and reactive DOM updates SHALL hold

### Requirement: Rich inline style dictionary verification [TEST-HTMLDSL-006]

- **Traces**: `REQ-HTMLDSL-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: static string, `Signal[str]`, snake_case and `--custom-prop` keys, values `0`, `0.0`, `""`, `None`, `False`, `True`, dict with mutated `Signal` values
- **Pass-Criteria**: Keys SHALL normalize, `None`/`False`/`""` SHALL be omitted, `0` SHALL serialize, `True` SHALL raise `TypeError`, and signal mutations SHALL update `style` in place.

#### Scenario: Traced requirement 006 holds
- **WHEN** elements with static and signal-backed `style` dictionaries covering every value class render and mutate
- **THEN** the DOM `style` attribute SHALL contain exact active declarations, omit `None`, `False`, and `""` properties, keep `0`, and the `True` value SHALL raise `TypeError`

### Requirement: Event and directive keyword bindings verification [TEST-HTMLDSL-007]

- **Traces**: `REQ-HTMLDSL-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: sync/async `on_*`, `bind=` valid and invalid, `textarea(bind=...)` with children, `ref=`, `preserve_children=` `bool` and non-`bool`, `key=`, invalid `on_*`/`ref=`
- **Pass-Criteria**: Valid bindings SHALL behave like dict-based elements with no `key` attribute, invalid `bind=` SHALL raise `WebComPyException`, and other invalid types `TypeError`.

#### Scenario: Traced requirement 007 holds
- **WHEN** elements using `on_*`, `bind=` with `Signal`/`Field`/computed/mismatched values, `ref=`, `preserve_children=`, `key=`, and invalid argument types are evaluated and mounted
- **THEN** listeners SHALL fire, two-way bindings SHALL sync, `DomNodeRef` SHALL capture the mounted node, no `key` attribute SHALL serialize, and invalid arguments SHALL raise the specified exception types

### Requirement: Child sequence flattening and sentinel filtering verification [TEST-HTMLDSL-008]

- **Traces**: `REQ-HTMLDSL-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: single child, tuple children, deeply nested lists/tuples/generators, `None` and `False` omission, `0`, `0.0`, and `""` preservation, `True` and arbitrary object rejection
- **Pass-Criteria**: Flattened children SHALL preserve exact document order, `None` and `False` SHALL emit no nodes, `0` and `""` SHALL be preserved, and `True` or non-renderable objects SHALL raise `TypeError`.

#### Scenario: Traced requirement 008 holds
- **WHEN** nested iterables, falsy sentinels, numeric zero, `True`, and unsupported objects are passed inside `[...]`
- **THEN** valid inputs SHALL produce exact flattened child nodes and `True` or unsupported objects SHALL raise `TypeError`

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
- **Boundary-Classes**: `api`; `cls`, `input_` `NumAttr` (`SignalBase`/`None`), `float` `value`, `a`/`button`/`img`/`select`, `elements.raw` (`TEXT`), negative `ref`/`on_click`
- **Pass-Criteria**: `ty` SHALL report zero diagnostics on positive `elements` and `elements.raw` fixtures (zero errors or warnings) and report errors on negative fixtures.

#### Scenario: Traced requirement 010 holds

- **WHEN** `ty` runs against positive (`input_(type="range", value=0.5, min=0, max=1.5, step=Signal(0.1))`, `input_(min=None)`, `a`, `button`, `img`, `select`, `ClassValue`), raw `TEXT` and helper export, and negative static typing fixtures for `webcompy.elements` and `webcompy.elements.raw`
- **THEN** positive fixtures SHALL pass with zero diagnostics, `ClassValue` and `webcompy.elements.raw` (`TEXT`) imports and calls SHALL pass with zero errors and zero warnings, and negative fixtures SHALL trigger type errors on every invalid call

### Requirement: Derived element re-expansion verification [TEST-HTMLDSL-011]

- **Traces**: `REQ-HTMLDSL-011`
- **Tier**: `tier-2`
- **Boundary-Classes**: reactive-class and bound `select` subscripted twice, radio and number `input_` rendered twice, discarded unmounted intermediates (`cls`, `style`, `bind`), repeated `ref=` subscript
- **Pass-Criteria**: Clones SHALL own distinct computeds, bound signals SHALL keep zero edges from discarded intermediates or after teardown, and a second `ref=` subscript SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 011 holds
- **WHEN** bound and reactive-class base elements are derived twice or via two-stage `[...]`, mounted, mutated, and torn down
- **THEN** clone updates SHALL stay independent, discarded unmounted intermediates SHALL leave zero consumer edges, teardown SHALL clear remaining edges, and the repeated `ref=` subscript SHALL raise `WebComPyException`

### Requirement: Eager slot fresh materialization verification [TEST-HTMLDSL-012]

- **Traces**: `REQ-HTMLDSL-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: one-child and multi-child eager slots, eager slot with a nested DSL component, open/close/reopen receiver, eager slot with a `webcompy.elements.raw`-built element
- **Pass-Criteria**: Shapes SHALL match (child as-is, one `FragmentElement`), later requests SHALL yield new nodes with equal markup, and non-re-derivable content SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 012 holds
- **WHEN** eager slots of each shape are rendered by a receiver that toggles their region open, closed, and open again
- **THEN** node identities SHALL differ across requests while markup stays equal, and non-re-derivable content (`raw.DIV`) SHALL raise `WebComPyComponentException` on the second request
