# Spec Delta

## ADDED Requirements

### Requirement: The framework SHALL auto-register built-in lexers on `webcompy.ui.code_block` import [REQ-LEXER-001]

- **Boundary**: `api`

Importing `webcompy.ui.code_block` SHALL register the built-in Python, Bash, and TOML lexers exactly once, each with `source="builtin"`. Each SHALL resolve by primary name, alias, and file extension, and a repeated import SHALL NOT register any built-in a second time.

#### Scenario: [API] Importing registers built-ins

- **WHEN** a developer writes `from webcompy.ui.code_block import CodeBlock`
- **THEN** the `python`, `bash`, and `toml` lexers SHALL be available via `get_lexer` by name, alias, and file extension
- **AND** `list_lexers()` SHALL include each built-in once with `source == "builtin"`

#### Scenario: [API] Re-importing does not double-register

- **WHEN** `webcompy.ui.code_block` is imported twice in the same process
- **THEN** each built-in lexer SHALL appear exactly once in the registry

### Requirement: The framework SHALL provide a `LexerNotFoundError` exception [REQ-LEXER-002]

- **Boundary**: `api`

The framework SHALL provide `LexerNotFoundError`, a `KeyError` subclass exported from `webcompy.ui.code_block`. `get_lexer` SHALL raise it when no registered name, alias, or file extension matches, and its message SHALL list the registered primary names.

#### Scenario: [API] Error includes available lexers

- **WHEN** `get_lexer("nonexistent")` is called
- **THEN** `LexerNotFoundError` SHALL be raised
- **AND** the error message SHALL list the currently registered primary names

### Requirement: The framework SHALL provide a `LexerInfo` dataclass for introspection [REQ-LEXER-003]

- **Boundary**: `api`

`LexerInfo` SHALL be a frozen dataclass with `name`, `aliases`, `file_extensions`, and `source` fields. `source` SHALL hold the registration label (`"builtin"`, `"custom"`, or `"pygments:<lexname>"`). `list_lexers()` SHALL return one record per lexer, sorted by `name`.

#### Scenario: [API] Inspecting a built-in lexer

- **WHEN** `list_lexers()` is called after importing `webcompy.ui.code_block`
- **THEN** each entry for a built-in SHALL have `source == "builtin"`
- **AND** the entry SHALL include the lexer's `name`, `aliases`, and `file_extensions`

### Requirement: The framework SHALL define a `register_lexer` API that supports override and source labeling [REQ-LEXER-004]

- **Boundary**: `api`

`register_lexer(lexer, *, override=False, source="custom")` SHALL register a lexer under its primary name, aliases, and file extensions, and SHALL store `source` for `list_lexers()`. A duplicate primary name SHALL raise `ValueError` unless `override=True`; a non-`Lexer` argument SHALL raise `TypeError`.

#### Scenario: [API] Forcing override of a built-in

- **WHEN** a developer calls `register_lexer(replacement, override=True)` with a replacement Python lexer
- **THEN** `get_lexer("python")` SHALL return the replacement instance
- **AND** `list_lexers()` SHALL show the new lexer with `source == "custom"`

### Requirement: Lexers SHALL yield tokens in source order [REQ-LEXER-005]

- **Boundary**: `contract`

`Lexer.tokenize(code)` SHALL yield `Token` objects in source order, and joining every token `value` SHALL reproduce the input exactly for every built-in lexer. Tokenization SHALL NOT drop, duplicate, or reorder source text; merging adjacent same-type tokens MAY occur only when the joined values are unchanged.

#### Scenario: [Contract] Token order matches source order

- **WHEN** `PythonLexer().tokenize("a + b")` is called
- **THEN** the token values SHALL be `a`, ` `, `+`, ` `, `b` in that order

#### Scenario: [Contract] Round-trip preserves the source text

- **WHEN** any built-in lexer's `tokenize` is called with arbitrary source code
- **THEN** joining every token `value` SHALL equal the input string exactly

#### Scenario: [Contract] Class definition keeps the class name in place

- **WHEN** `PythonLexer().tokenize` is called with `"class Counter:\n    def __init__(self):\n        self.count = 0\n"`
- **THEN** a `Token(TokenType.FUNCTION, "Counter")` SHALL appear between the `class` keyword and the `:` token
- **AND** joining every token `value` SHALL equal the input

### Requirement: Lexers SHALL handle empty input and invalid input without raising [REQ-LEXER-006]

- **Boundary**: `contract`

`Lexer.tokenize("")` SHALL yield zero tokens. For syntactically invalid input no built-in lexer SHALL raise: `PythonLexer` SHALL yield one `IDENTIFIER` token holding the whole input when the input cannot be tokenized, and `BashLexer` and `TomlLexer` SHALL yield tokens whose joined values equal the input.

#### Scenario: [Contract] Empty input yields no tokens

- **WHEN** any built-in lexer's `tokenize` is called with `""`
- **THEN** the iterator SHALL yield zero tokens

#### Scenario: [Contract] Invalid Python still tokenizes

- **WHEN** `PythonLexer().tokenize("def foo(:")` is called
- **THEN** exactly one `IDENTIFIER` token holding `"def foo(:"` SHALL be yielded
- **AND** no exception SHALL be raised

### Requirement: BashLexer SHALL yield variable references as IDENTIFIER tokens [REQ-LEXER-007]

- **Boundary**: `contract`

`BashLexer` SHALL emit each `$NAME` or `${NAME}` reference, where `NAME` matches `[A-Za-z_][A-Za-z0-9_]*`, as a single `IDENTIFIER` token. The token `value` SHALL preserve the reference exactly as written, including the leading `$` and any braces.

#### Scenario: [Contract] Bare variable reference

- **WHEN** `BashLexer().tokenize("echo $HOME")` is called
- **THEN** the iterator SHALL yield a `Token(TokenType.IDENTIFIER, "$HOME")`
- **AND** it SHALL NOT yield any token whose `value` is `"HOME"`

#### Scenario: [Contract] Braced variable reference

- **WHEN** `BashLexer().tokenize("echo ${PATH}")` is called
- **THEN** the iterator SHALL yield a `Token(TokenType.IDENTIFIER, "${PATH}")`
- **AND** it SHALL NOT yield any token whose `value` is `"PATH"`

### Requirement: PythonLexer SHALL emit the defined name immediately after `class`/`def` [REQ-LEXER-008]

- **Boundary**: `contract`

When the name after `def`, `class`, or `async def` is emitted, `PythonLexer` SHALL classify it as `FUNCTION` at its source position, before any following punctuation, with or without parentheses. This SHALL take precedence over builtin classification for that name.

#### Scenario: [Contract] Function name follows def

- **WHEN** `PythonLexer().tokenize("def foo(): pass")` is called
- **THEN** a `Token(TokenType.FUNCTION, "foo")` SHALL be emitted immediately after the whitespace following `def`

#### Scenario: [Contract] Class name without parentheses is emitted in place

- **WHEN** `PythonLexer().tokenize` is called with `"class Event:\n    type: str\n"`
- **THEN** a `Token(TokenType.FUNCTION, "Event")` SHALL be emitted before the `:` token
- **AND** no token SHALL be emitted after the final newline

#### Scenario: [Contract] Class name is not displaced by a later call

- **WHEN** `PythonLexer().tokenize` is called with `"class ChatMessage:\n    user: str\n\nws = use_websocket(\"/api/chat\")\n"`
- **THEN** the `Token(TokenType.FUNCTION, "ChatMessage")` SHALL appear before the `:` token of the class line
- **AND** no token with value `"ChatMessage"` SHALL be emitted adjacent to the `use_websocket` call's `(` operator

#### Scenario: [Contract] Class with bases still highlights the name

- **WHEN** `PythonLexer().tokenize("class Foo(Bar):\n    pass\n")` is called
- **THEN** a `Token(TokenType.FUNCTION, "Foo")` SHALL be emitted before the `(` token
- **AND** `Bar` SHALL be emitted as `TokenType.IDENTIFIER`

#### Scenario: [Contract] Defined name shadows a builtin

- **WHEN** `PythonLexer().tokenize("def type(x):\n    return x\n")` is called
- **THEN** `type` SHALL be emitted as `TokenType.FUNCTION`

### Requirement: PythonLexer SHALL classify operator tokens per Pygments conventions [REQ-LEXER-009]

- **Boundary**: `contract`

`PythonLexer` SHALL emit the operator tokens `(`, `)`, `[`, `]`, `{`, `}`, `:`, `,`, `;` as `PUNCTUATION` and all other operator tokens as `OPERATOR`, matching the Pygments `Punctuation` and `Operator` classes.

#### Scenario: [Contract] Punctuation characters in a def statement

- **WHEN** `PythonLexer().tokenize("def foo(): pass")` is called
- **THEN** the first token SHALL be `Token(TokenType.KEYWORD, "def")`
- **AND** the third token SHALL be `Token(TokenType.FUNCTION, "foo")`
- **AND** the tokens for `(`, `)`, and `:` SHALL be `TokenType.PUNCTUATION`

#### Scenario: [Contract] Operators are not punctuation

- **WHEN** `PythonLexer().tokenize("x = a[0] + f(b, c)")` is called
- **THEN** the tokens for `=`, `+`, and `.` SHALL be `TokenType.OPERATOR`
- **AND** the tokens for `[`, `]`, `(`, `,`, and `)` SHALL be `TokenType.PUNCTUATION`
- **AND** joining every token `value` SHALL equal the input

### Requirement: PythonLexer SHALL color f-string literal content as STRING [REQ-LEXER-010]

- **Boundary**: `contract`

For f-strings, `PythonLexer` SHALL emit the start, literal middle, and end parts as `STRING` tokens. Parts inside replacement fields SHALL be tokenized as ordinary Python tokens, so a bare name there SHALL be `IDENTIFIER`.

#### Scenario: [Contract] f-string literal parts are STRING tokens

- **WHEN** `PythonLexer().tokenize` is called with `"msg = f\"hello {name}\"\n"`
- **THEN** the `f"`, `hello `, and closing `"` parts SHALL be emitted as `TokenType.STRING`
- **AND** `name` inside the replacement field SHALL be emitted as `TokenType.IDENTIFIER`
- **AND** joining every token `value` SHALL equal the input

### Requirement: PythonLexer SHALL classify soft keywords by context [REQ-LEXER-011]

- **Boundary**: `contract`

`match` and `case` SHALL be `KEYWORD` only when the next significant token on the same logical line can start a pattern: a `NAME` that is not a keyword other than `None`, `True`, or `False`, or a `STRING` or `NUMBER` token. Otherwise they SHALL be `IDENTIFIER`; `type` SHALL follow builtin classification and `_` SHALL be `IDENTIFIER`.

#### Scenario: [Contract] match used as a variable

- **WHEN** `PythonLexer().tokenize("match = re.match(pattern, text)\n")` is called
- **THEN** both occurrences of `match` SHALL be emitted as `TokenType.IDENTIFIER`

#### Scenario: [Contract] match used as a variable at the end of a statement

- **WHEN** `PythonLexer().tokenize("x = match\nprint(x)\n")` is called
- **THEN** `match` SHALL be emitted as `TokenType.IDENTIFIER`

#### Scenario: [Contract] match statement keeps the keyword

- **WHEN** `PythonLexer().tokenize("match command:\n    case _: pass\n")` is called
- **THEN** the first `match` SHALL be emitted as `TokenType.KEYWORD`

#### Scenario: [Contract] match used before a hard keyword

- **WHEN** `PythonLexer().tokenize("for match in re.finditer(pattern, text):\n    pass\n")` is called
- **THEN** `match` SHALL be emitted as `TokenType.IDENTIFIER`

#### Scenario: [Contract] case literal patterns keep the keyword

- **WHEN** `PythonLexer().tokenize('match point:\n    case None: pass\n    case 1: pass\n    case "a": pass\n')` is called
- **THEN** `match` SHALL be emitted as `TokenType.KEYWORD`
- **AND** each `case` SHALL be emitted as `TokenType.KEYWORD`

#### Scenario: [Contract] type builtin call

- **WHEN** `PythonLexer().tokenize("t = type(obj)\n")` is called
- **THEN** `type` SHALL be emitted as `TokenType.BUILTIN`

#### Scenario: [Contract] throwaway underscore

- **WHEN** `PythonLexer().tokenize("for _ in range(3):\n    pass\n")` is called
- **THEN** `_` SHALL be emitted as `TokenType.IDENTIFIER`

### Requirement: PythonLexer SHALL recognize decorators only at statement start [REQ-LEXER-012]

- **Boundary**: `contract`

`PythonLexer` SHALL treat `@` as a decorator start only at the beginning of a logical line: start of input, or immediately after a newline or indent token. The following name SHALL be `DECORATOR`. An `@` in expression position SHALL NOT classify the following name as `DECORATOR`.

#### Scenario: [Contract] Matrix multiplication is not a decorator

- **WHEN** `PythonLexer().tokenize("c = a @ b\n")` is called
- **THEN** no token SHALL be emitted as `TokenType.DECORATOR`
- **AND** `b` SHALL be emitted as `TokenType.IDENTIFIER`

#### Scenario: [Contract] Line-start decorator still works

- **WHEN** `PythonLexer().tokenize("@property\ndef x(self): pass\n")` is called
- **THEN** `property` SHALL be emitted as `TokenType.DECORATOR`

### Requirement: TomlLexer SHALL match datetimes in strict RFC 3339 shape [REQ-LEXER-013]

- **Boundary**: `contract`

`TomlLexer` SHALL recognize a date or datetime only in the shapes `YYYY-MM-DD` and `YYYY-MM-DD` followed by `HH:MM:SS` (separated by `T` or a space), with optional fractional seconds and optional offset, emitting the whole literal as one `STRING` token. The match SHALL NOT extend past the literal.

#### Scenario: [Contract] Date with trailing comment

- **WHEN** `TomlLexer().tokenize("d = 2024-01-01  # release date\n")` is called
- **THEN** a `Token(TokenType.STRING, "2024-01-01")` SHALL be emitted for the date
- **AND** a separate `Token(TokenType.COMMENT, "# release date")` SHALL be emitted

#### Scenario: [Contract] Full datetime still matches

- **WHEN** `TomlLexer().tokenize("t = 2024-01-01T10:20:30Z\n")` is called
- **THEN** a single `Token(TokenType.STRING, "2024-01-01T10:20:30Z")` SHALL be emitted

### Requirement: TomlLexer SHALL recognize hexadecimal, octal, and binary integers [REQ-LEXER-014]

- **Boundary**: `contract`

`TomlLexer` SHALL emit hexadecimal (`0x`), octal (`0o`), and binary (`0b`) integer literals as single `NUMBER` tokens, preserving the complete literal including the prefix. Underscores inside the digits SHALL remain part of the token `value`.

#### Scenario: [Contract] Hexadecimal integer

- **WHEN** `TomlLexer().tokenize("mask = 0x10\n")` is called
- **THEN** a `Token(TokenType.NUMBER, "0x10")` SHALL be emitted

### Requirement: BashLexer SHALL yield special variables as single IDENTIFIER tokens [REQ-LEXER-015]

- **Boundary**: `contract`

`BashLexer` SHALL emit each positional parameter `$0` to `$9` and each special parameter `$@`, `$*`, `$#`, `$?`, `$-`, `$!`, `$$` as a single `IDENTIFIER` token whose `value` preserves the parameter exactly, including the leading `$`.

#### Scenario: [Contract] Positional parameter

- **WHEN** `BashLexer().tokenize("echo $1")` is called
- **THEN** the iterator SHALL yield a `Token(TokenType.IDENTIFIER, "$1")`
- **AND** it SHALL NOT yield a separate token whose value is `"$"` or `"1"`

### Requirement: BashLexer SHALL start comments only at line start or after whitespace [REQ-LEXER-016]

- **Boundary**: `contract`

`BashLexer` SHALL start a comment at `#` only at the beginning of a line or immediately after a space or tab. A `#` inside an unquoted word SHALL NOT start a comment and SHALL NOT yield a `COMMENT` token.

#### Scenario: [Contract] Hash inside a word

- **WHEN** `BashLexer().tokenize("echo a#b\n")` is called
- **THEN** no `TokenType.COMMENT` token SHALL be emitted
- **AND** joining every token `value` SHALL equal the input

#### Scenario: [Contract] Ordinary trailing comment

- **WHEN** `BashLexer().tokenize("echo a # b\n")` is called
- **THEN** a `Token(TokenType.COMMENT, "# b")` SHALL be emitted

## REMOVED Requirements

### Requirement: The framework SHALL auto-register built-in lexers on `webcompy.ui.code_block` import
**Reason**: Refreshed with a REQ-LEXER identifier, a single Boundary, and a body under 400 characters.
**Migration**: Replaced by REQ-LEXER-001 in the ADDED Requirements of this delta.

### Requirement: The framework SHALL provide a `LexerNotFoundError` exception
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-002 in the ADDED Requirements of this delta.

### Requirement: The framework SHALL provide a `LexerInfo` dataclass for introspection
**Reason**: Refreshed with sorted `list_lexers()` output stated in the body.
**Migration**: Replaced by REQ-LEXER-003 in the ADDED Requirements of this delta.

### Requirement: The framework SHALL define a `register_lexer` API that supports override and source labeling
**Reason**: Refreshed with the verified `TypeError` for a non-`Lexer` argument.
**Migration**: Replaced by REQ-LEXER-004 in the ADDED Requirements of this delta.

### Requirement: Lexers SHALL yield tokens in source order
**Reason**: Refreshed with the round-trip invariant stated compactly in the body and cases in scenarios.
**Migration**: Replaced by REQ-LEXER-005 in the ADDED Requirements of this delta.

### Requirement: Lexers SHALL handle empty input and invalid input gracefully
**Reason**: The vague word in the title and body was removed; invalid-input behavior was corrected to the verified single-token fallback.
**Migration**: Replaced by REQ-LEXER-006 in the ADDED Requirements of this delta.

### Requirement: BashLexer SHALL yield variable references as IDENTIFIER tokens
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-007 in the ADDED Requirements of this delta.

### Requirement: PythonLexer SHALL emit the defined name immediately after `class`/`def`
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-008 in the ADDED Requirements of this delta.

### Requirement: PythonLexer SHALL classify operator tokens per Pygments conventions
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-009 in the ADDED Requirements of this delta.

### Requirement: PythonLexer SHALL color f-string literal content as STRING
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-010 in the ADDED Requirements of this delta.

### Requirement: PythonLexer SHALL classify soft keywords by context
**Reason**: Refreshed with the universal pattern-start rule in the body and concrete cases in scenarios.
**Migration**: Replaced by REQ-LEXER-011 in the ADDED Requirements of this delta.

### Requirement: PythonLexer SHALL recognize decorators only at statement start
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-012 in the ADDED Requirements of this delta.

### Requirement: TomlLexer SHALL match datetimes in strict RFC 3339 shape
**Reason**: Refreshed with a REQ-LEXER identifier and the separator stated in the body.
**Migration**: Replaced by REQ-LEXER-013 in the ADDED Requirements of this delta.

### Requirement: TomlLexer SHALL recognize hexadecimal, octal, and binary integers
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-014 in the ADDED Requirements of this delta.

### Requirement: BashLexer SHALL yield special variables as single IDENTIFIER tokens
**Reason**: Refreshed with a REQ-LEXER identifier and a single Boundary.
**Migration**: Replaced by REQ-LEXER-015 in the ADDED Requirements of this delta.

### Requirement: BashLexer SHALL start comments only at line start or after whitespace
**Reason**: Refreshed with the verified space-or-tab rule stated in the body.
**Migration**: Replaced by REQ-LEXER-016 in the ADDED Requirements of this delta.
