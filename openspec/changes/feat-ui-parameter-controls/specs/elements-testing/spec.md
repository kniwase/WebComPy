## MODIFIED Requirements

### Requirement: Two-way binding verification [TEST-ELEM-028]

- **Traces**: `REQ-ELEM-028`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; text/number/range/checkbox/radio/select two-way binding, `0` preservation, multiple-select `WebComPyException`, SSR attribute-only render, `:bind` DOM omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each supported element (including `range`) syncs both ways; no `:bind` key reaches the DOM.

#### Scenario: Traced requirement 028 holds

- **WHEN** the api behavior for two-way binding (including `input[type="range"]` with `0` and float values) is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Number conversion verification [TEST-ELEM-029]

- **Traces**: `REQ-ELEM-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `number`/`range` `int`/`float` (`"42"` -> `42.0`), `0`/`0.0`, Option-C DOM/signal/Field state, same-value recovery
- **Pass-Criteria**: SHALL convert `int`/`float` preserving `0`/`0.0`, keep DOM text and signal on bad input with `Field` dirty/invalid, and clear parse error on same valid value.

#### Scenario: Traced requirement 029 holds

- **WHEN** `number` and `range` `:bind` write-back receives `"42"`, `"0"`, `"1.25"`, `"0.0"`, `""`, `"-"`, and `"5"` recovering `Field(Signal(5))`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Binding validation verification [TEST-ELEM-030]

- **Traces**: `REQ-ELEM-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; non-writable signal rejection, element-type mismatch (`bool`/`str`/numeric for `number` and `range`), missing radio static `value`, reactive `type` rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: invalid kind, type (including non-numeric `range`), radio value, and dynamic type each raise `WebComPyException`.

#### Scenario: Traced requirement 030 holds

- **WHEN** the api behavior for binding validation (including `range` with a non-numeric signal) is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
