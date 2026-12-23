# Delta for inspect-cli

## MODIFIED Requirements

### Requirement: The inspect query command shall retrieve DOM element properties [REQ-INSPECT-005]

- **Boundary**: `api`

`query <url> <selector>` SHALL return `{"results": [...]}` for `--property` values `text` (default), `html`, `attr:NAME`, `visible`, or `count`. When at least one element matches, `count` yields `[len(elements)]`; when zero elements match in `v0.0.20`, `results` is `[]`; an unknown property on a matched element SHALL print a JSON error and exit `1`.

#### Scenario: [API] Querying element text

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "h1" --property text`
- **THEN** JSON output SHALL include `{"results": ["Hello World"]}`

#### Scenario: [API] Querying element visibility

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "#webcompy-app" --property visible`
- **THEN** JSON output SHALL include `{"results": [true]}`

#### Scenario: [API] Querying multiple elements

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "li" --property text` and three `<li>` elements exist
- **THEN** JSON output SHALL include `{"results": ["Item 1", "Item 2", "Item 3"]}`

#### Scenario: [API] Zero-match count query returns empty results list in v0.0.20

- **WHEN** `webcompy inspect query http://localhost:8080/ ".nonexistent" --property count` runs with zero matched elements
- **THEN** JSON output SHALL equal `{"results": []}`

### Requirement: The inspect pyexec command shall evaluate Python code in a Direct Pyodide harness session [REQ-INSPECT-012]

- **Boundary**: `contract`

`pyexec` SHALL evaluate CODE, `--file`, or `--repl` stdin in a Direct Pyodide harness session (supporting `--wait-for` and `--repl-timeout`, default `300`s, exiting `124` on idle timeout and `130` on `SIGINT`), independent of `inspect` and prod servers, printing JSON (`stdout`, `stderr`, `result_repr`, `console_error_delta`, `exc_type`, `traceback`); invalid sources SHALL exit `2`.

#### Scenario: [Contract] Single-shot pyexec returns JSON

- **WHEN** a developer runs `webcompy inspect pyexec "print(2+2)"`
- **THEN** JSON output SHALL contain `"stdout": "4\n"` with `result_repr` equal to `"None"`
- **AND** for `webcompy inspect pyexec "2+2"`, `result_repr` SHALL equal `"4"`

#### Scenario: [Contract] pyexec via --file

- **WHEN** a developer runs `webcompy inspect pyexec --file ./snippet.py`
- **THEN** the contents of `snippet.py` SHALL be evaluated in the harness session and the same JSON shape SHALL be returned

#### Scenario: [Contract] pyexec captures exception

- **WHEN** a developer runs `webcompy inspect pyexec "1/0"`
- **THEN** JSON output SHALL contain `"exc_type": "ZeroDivisionError"` and a non-null `traceback` string

#### Scenario: [Contract] pyexec REPL mode loops in the same interpreter

- **WHEN** a developer starts `webcompy inspect pyexec --repl` and sends `"x=1"` then `"x+1"` on stdin
- **THEN** the second evaluation SHALL return `result_repr` equal to `"2"` in the same harness session

#### Scenario: [Contract] pyexec --repl-timeout and --wait-for control session wait and idle exit

- **WHEN** `webcompy inspect pyexec --wait-for "#ready" "2+2"` runs or `--repl --repl-timeout 1` idles past timeout
- **THEN** `--wait-for` SHALL await `#ready` before evaluation and idle REPL timeout SHALL exit `124`

#### Scenario: [Contract] pyexec does not run on the production server

- **WHEN** a production `webcompy start` server is running on some port and a developer runs `webcompy inspect pyexec "2+2"`
- **THEN** `pyexec` SHALL NOT contact that server
- **AND** evaluation SHALL occur in its own harness session
