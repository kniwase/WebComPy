# Spec Delta

## Purpose

Verification specification for `html-dsl`: traces every `REQ-HTMLDSL-*` requirement 1-to-1 to deterministic, environment-independent pass criteria across unit, acceptance, and browser test tiers.

## ADDED Requirements

### Requirement: Dual-surface lowercase factories and aliases verification [TEST-HTMLDSL-001]

- **Traces**: `REQ-HTMLDSL-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: direct and lazy `webcompy.html` access, lowercase `webcompy.elements.html` factories, `del_`/`input_`/`map_`/`object_` and `html.input`/`html.map`/`html.object` aliases, uppercase coexistence
- **Pass-Criteria**: Direct and namespace lowercase calls SHALL produce the same tag names and rendered HTML as legacy uppercase factories, and all aliases SHALL resolve to their exact HTML tag names.

#### Scenario: Traced requirement 001 holds
- **WHEN** direct imports, namespace lowercase factories, collision-safe aliases, and uppercase factories are rendered through server HTML serialization
- **THEN** every produced element tag name and serialized HTML string SHALL match the expected tag and markup with exact equality

### Requirement: Immutable call-and-subscript construction verification [TEST-HTMLDSL-002]

- **Traces**: `REQ-HTMLDSL-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `tag(**attrs)`, `tag[children]`, `tag(**attrs)[children]`, repeated `[...]` indexing on a shared base `Element`, double subscripting on a populated `Element`
- **Pass-Criteria**: Shared base elements SHALL remain unmutated across multiple subscript derivations, and subscripting an element with existing children SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 002 holds
- **WHEN** a base `Element` is subscripted twice with distinct children and a populated `Element` is subscripted a second time
- **THEN** the base element SHALL retain zero children, each derived element SHALL render only its own children, and the double-subscript call SHALL raise `WebComPyException`

### Requirement: Void element factory and bare placement verification [TEST-HTMLDSL-003]

- **Traces**: `REQ-HTMLDSL-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: bare `br`/`hr`/`wbr` inside `[...]`, called `img(src=...)`/`input_(type=...)`, invalid subscripting on called and uncalled void factories
- **Pass-Criteria**: Bare void factories SHALL materialize in place as void nodes (`<br>`, `<hr>`, `<wbr>`), and any `[...]` subscripting on a void factory or void element SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 003 holds
- **WHEN** bare and called void factories are rendered inside parent elements and subscripted directly
- **THEN** valid trees SHALL serialize void tags without closing tags and void subscript attempts SHALL raise `WebComPyException`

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
- **Tier**: `tier-2`
- **Boundary-Classes**: static string, `Signal[str]`, static list with `None`/`False`/`""`, list containing `Signal[str]`, static dict, dict containing `Signal[bool]` toggled true/false/empty
- **Pass-Criteria**: Static class collections SHALL fold without allocating reactive computed wrappers, and signal-backed lists/dicts SHALL update the mounted DOM `class` attribute across initial render, hydration, and signal mutations.

#### Scenario: Traced requirement 005 holds
- **WHEN** static and signal-backed list and dict `cls` definitions are mounted and their backing signals mutate
- **THEN** the rendered `class` attribute SHALL match the space-joined active tokens at every step with zero extra whitespace

### Requirement: Rich inline style dictionary verification [TEST-HTMLDSL-006]

- **Traces**: `REQ-HTMLDSL-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: static string, `Signal[str]`, static dict with snake_case and `--custom-prop` keys, dict with `None`/`False` omissions, dict with `Signal` values mutated at runtime
- **Pass-Criteria**: Underscore keys SHALL convert to hyphenated CSS properties, `--` prefixes SHALL remain unaltered, `None`/`False` entries SHALL be omitted, and signal mutations SHALL update the DOM `style` attribute in place.

#### Scenario: Traced requirement 006 holds
- **WHEN** elements with static and signal-backed `style` dictionaries render and mutate
- **THEN** the DOM `style` attribute SHALL contain exact active declarations and omit `None` or `False` properties

### Requirement: Event and directive keyword bindings verification [TEST-HTMLDSL-007]

- **Traces**: `REQ-HTMLDSL-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: sync/async `on_click`/`on_input`, `bind=` with `Signal`/`Field`, `ref=` with `DomNodeRef`, `preserve_children=True`, `key=`, invalid `on_*`/`ref=` types
- **Pass-Criteria**: Listeners SHALL fire on dispatched events, two-way bindings SHALL sync DOM and signal values, `DomNodeRef` SHALL capture the mounted node, `key` SHALL stay out of HTML attributes, and invalid types SHALL raise `TypeError`.

#### Scenario: Traced requirement 007 holds
- **WHEN** elements using `on_*`, `bind=`, `ref=`, `preserve_children=`, `key=`, and invalid argument types are evaluated and mounted
- **THEN** valid bindings SHALL operate identically to dictionary-based elements, no `key` attribute SHALL serialize, and invalid argument types SHALL raise `TypeError`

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
- **Boundary-Classes**: `slot("name")[...]`, `slot("name", lambda: ...)`, `slot(lambda: ...)`, unrendered lazy slot, subscripted lazy `SlotEntry`, non-callable generator, `SlotEntry` inside a plain `Element`
- **Pass-Criteria**: Eager and lazy slots SHALL project expected content into `context.slots`, unrendered lazy generators SHALL have call count `0`, and invalid `SlotEntry` usages SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 009 holds
- **WHEN** eager and lazy `slot()` entries are passed to components and invalid placements or arguments are exercised
- **THEN** valid slots SHALL render expected content with lazy call count `0` when unused, and invalid usages SHALL raise `WebComPyComponentException`

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: typed valid global attributes, tag-specific attributes on `input_`/`a`/`button`/`img`/`select`, typed `EventHandler` callbacks, negative type-check fixtures for wrong `ref` and `on_click` types
- **Pass-Criteria**: `pyright` SHALL report zero diagnostics on positive typed DSL fixtures and SHALL report expected type errors on negative fixtures.

#### Scenario: Traced requirement 010 holds
- **WHEN** `pyright` runs against positive and negative static typing fixtures for `webcompy.html`
- **THEN** positive fixtures SHALL pass with zero errors and negative fixtures SHALL trigger type errors on every invalid call
