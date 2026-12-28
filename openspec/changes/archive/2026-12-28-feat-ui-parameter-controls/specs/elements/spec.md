## MODIFIED Requirements

### Requirement: Form elements shall support `:bind` two-way binding [REQ-ELEM-028]

- **Boundary**: `api`

`:bind` SHALL two-way bind a writable signal to supported form elements (text-like inputs, number, range, checkbox, radio, textarea, select) by expanding at construction into a bound attribute plus an event write-back. The `:bind` key SHALL NOT reach the DOM.

#### Scenario: [API] Text input two-way binding

- **WHEN** a text input binds a signal holding `"hello"`
- **THEN** the `value` attribute SHALL render `"hello"` with no `:bind` attribute in the DOM
- **WHEN** the user types
- **THEN** the signal SHALL become the entered value
- **WHEN** the signal is set to `"world"`
- **THEN** the DOM attribute SHALL update

#### Scenario: [API] Range input two-way binding

- **WHEN** a range input binds a numeric signal holding `0` or `0.5`
- **THEN** the `value` attribute SHALL render `"0"` or `"0.5"` and user input events SHALL update the signal to the parsed numeric value

#### Scenario: [API] Checkbox binding

- **WHEN** a checkbox binds a false boolean signal
- **THEN** `checked` SHALL reflect the signal
- **AND** on change the signal SHALL become the checkbox state

#### Scenario: [API] Radio group binding

- **WHEN** two radios share one signal with values `"a"` and `"b"`
- **THEN** the radio whose value equals the signal SHALL be checked
- **WHEN** the second radio fires change with checked true
- **THEN** the signal SHALL become `"b"` and the first radio SHALL uncheck reactively

#### Scenario: [API] Template radio value compared as string

- **WHEN** a template radio with `value="1"` binds an integer signal `1`
- **THEN** the radio SHALL NOT be checked, because the template value compares as a string
- **AND** the element API form with a non-string value SHALL compare without coercion

#### Scenario: [API] Select two-way binding

- **WHEN** a select binds a signal holding `"a"`
- **THEN** the select `value` SHALL render `"a"`
- **WHEN** the user picks the second option
- **THEN** the signal SHALL become `"b"` on change, and programmatic sets SHALL update the selection

#### Scenario: [API] Multiple select rejected

- **WHEN** a multiple select with `:bind` is constructed
- **THEN** `WebComPyException` SHALL be raised stating multiple selects are unsupported

#### Scenario: [API] SSR renders bound attribute only

- **WHEN** a bound element renders on the server
- **THEN** the HTML SHALL contain the bound attribute with the initial signal value
- **AND** no event registration SHALL occur server-side

### Requirement: `:bind` write-back for number inputs shall convert to the Signal's numeric type [REQ-ELEM-029]

- **Boundary**: `api`

Write-back for `number` and `range` inputs SHALL convert parseable text to `int` when the signal holds an integer (excluding `bool`), else `float` (so `"42"` becomes `42.0` on a `float` signal), preserving numeric `0`/`0.0`. Under Option-C, empty or unparseable text SHALL leave the signal unchanged, preserve DOM text, mark any bound `Field` dirty with parse-error state; valid input clears it even if unchanged (`5 -> "" -> "5"`).

#### Scenario: [API] Integer conversion

- **WHEN** a user enters `"42"` or `"0"` in a `number` or `range` input bound to an integer signal
- **THEN** the signal SHALL become integer `42` or `0`

#### Scenario: [API] Float conversion

- **WHEN** a user enters `"1.25"`, `"0.0"`, or `"42"` in a `number` or `range` input bound to a float signal
- **THEN** the signal SHALL become float `1.25`, `0.0`, or `42.0`

#### Scenario: [API] Empty input skipped

- **WHEN** the user clears a number input bound to signal `5`
- **THEN** the signal SHALL remain `5`

#### Scenario: [API] Unparseable input sets Option-C error and recovers on same value

- **WHEN** the user clears a number input or enters `"-"` while bound to `Field(Signal(5))` and then enters `"5"`
- **THEN** the signal SHALL remain `5`, DOM text SHALL remain `""` or `"-"` with `dirty` and parse-error invalid state, and entering `"5"` SHALL clear the parse error

### Requirement: `:bind` shall validate the Signal kind and value type at construction time [REQ-ELEM-030]

- **Boundary**: `api`

`:bind` SHALL require a writable signal and SHALL validate its value type per element (string for text-like, textarea, select; numeric for `number` and `range`; boolean for checkbox; static value for radio; static type attribute). Violations SHALL raise `WebComPyException`.

#### Scenario: [API] Computed and non-writable values rejected

- **WHEN** `:bind` receives a computed, read-only, reactive collection, or non-signal value
- **THEN** `WebComPyException` SHALL be raised stating a writable signal is required

#### Scenario: [API] Value-type mismatch rejected naming the required type

- **WHEN** a checkbox binds a string signal or a `range` input binds a string signal
- **THEN** `WebComPyException` SHALL be raised naming the required type (`bool` or numeric)

#### Scenario: [API] Select with non-string signal rejected

- **WHEN** a select binds a boolean signal
- **THEN** `WebComPyException` SHALL be raised naming the required type `str`

#### Scenario: [API] Radio without static value rejected

- **WHEN** a radio without a `value` attribute uses `:bind`
- **THEN** `WebComPyException` SHALL be raised stating a static `value` attribute is required

#### Scenario: [API] Dynamic type attribute rejected

- **WHEN** an input combines a reactive `type` attribute with `:bind`
- **THEN** `WebComPyException` SHALL be raised stating a static `type` attribute is required
