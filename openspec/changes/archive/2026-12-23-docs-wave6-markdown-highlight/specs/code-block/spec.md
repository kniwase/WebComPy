# Spec Delta

## ADDED Requirements

### Requirement: The framework SHALL provide a `CodeBlock` component [REQ-CODEBLK-001]

- **Boundary**: `end-user`

`CodeBlock` SHALL accept `code` (`str` or a signal) and `lang` props and render `<pre class="code-block"><code class="language-{lang}">` with token `<span>` elements as direct children of `<code>` and no wrapper element. Token text SHALL be HTML-escaped. Empty code SHALL render no spans; an unknown language or zero tokens SHALL render one escaped span with class `tok-ident`.

#### Scenario: [EndUser] Rendering a static code block

- **WHEN** a template renders `CodeBlock` with static `code` `"def foo(): pass"` and `lang` `"python"`
- **THEN** the HTML SHALL contain `<pre class="code-block"><code class="language-python">`
- **AND** the `<code>` child nodes SHALL be exactly the token `<span>` elements, with no wrapper element and all `<`, `>`, `&`, and `"` characters escaped
- **AND** the inspected children SHALL equal per-token span elements with text children, matching the `highlight()` spans for the same input exactly
- **AND** the server-rendered and client-rendered HTML SHALL be identical

#### Scenario: [EndUser] Rendering a dynamic code block

- **WHEN** `CodeBlock` receives a signal as `code` and the signal value changes after the initial render
- **THEN** the displayed spans SHALL be re-rendered from tokens of the new value, in pure Python with no client-side JavaScript
- **AND** the span classes and text SHALL equal the `highlight()` spans for the new value exactly

#### Scenario: [EndUser] Unknown language falls back to a single tok-ident span

- **WHEN** `CodeBlock` receives `lang` `"nonexistent-language"` and non-empty code
- **THEN** `<code>` SHALL contain exactly one direct child `<span class="tok-ident">` holding the escaped code
- **AND** the component SHALL NOT raise `LexerNotFoundError`
- **AND** the same fallback SHALL apply when a registered lexer returns no tokens for the code

#### Scenario: [EndUser] Empty code renders no token spans

- **WHEN** `CodeBlock` receives an empty `code` string
- **THEN** the `<code>` element SHALL have no children
- **AND** this SHALL hold even when the language is unknown

#### Scenario: [EndUser] Hydration adopts prerendered token spans

- **WHEN** a server-rendered code block hydrates in the browser and client tokenization matches the prerendered content
- **THEN** the prerendered `<pre>`, `<code>`, and token span nodes SHALL be adopted, neither removed nor recreated
- **AND** matching span text SHALL NOT be rewritten

#### Scenario: [EndUser] Static code block invalidates when the lexer registry changes

- **WHEN** a static `CodeBlock` has rendered a language and `register_lexer` with `override=True` or a registry reset then runs
- **THEN** subsequent renders SHALL reflect the current lexer for that language
- **AND** subsequent renders SHALL NOT reuse stale cached token spans from the previous lexer

### Requirement: The framework SHALL provide a `highlight(code, lang)` function [REQ-CODEBLK-002]

- **Boundary**: `api`

`highlight(code, lang)` SHALL return a string of HTML token `<span>` elements for `code` in `lang`, with each token value HTML-escaped. Empty code SHALL return an empty string. An unknown language or zero tokens SHALL return exactly one `<span class="tok-ident">` containing the escaped code, and `highlight` SHALL NOT raise `LexerNotFoundError`.

#### Scenario: [API] Calling highlight directly

- **WHEN** a developer calls `highlight("print('hi')", "python")`
- **THEN** the result SHALL be an HTML string containing exactly the token spans for the input
- **AND** every `<`, `>`, `&`, and quote character in the input SHALL be HTML-escaped

#### Scenario: [API] Unknown language falls back to a single tok-ident span

- **WHEN** `highlight(code, "nonexistent-language")` is called with non-empty code
- **THEN** the result SHALL equal one `<span class="tok-ident">` element containing the code HTML-escaped
- **AND** the function SHALL NOT raise `LexerNotFoundError`
- **AND** the same fallback SHALL apply when a registered lexer returns no tokens, while empty code SHALL return `""` for any language

### Requirement: The framework SHALL emit dual class names for Pygments compatibility [REQ-CODEBLK-003]

- **Boundary**: `end-user`

Each token `<span>` SHALL carry its semantic class `tok-{type}` first and, when a Pygments short class exists for that token type, that short class second. `IDENTIFIER` SHALL carry only `tok-ident`. The emitted classes SHALL be identical for `CodeBlock` and `highlight()` in server and client rendering.

#### Scenario: [EndUser] A token has a Pygments short class

- **WHEN** a Python keyword token is rendered by `CodeBlock` or `highlight()`
- **THEN** the `<span>` class SHALL equal exactly `tok-kw k`, in that order
- **AND** a stylesheet rule for either class SHALL match the span

#### Scenario: [EndUser] An identifier has no Pygments short class

- **WHEN** a generic identifier token is rendered
- **THEN** the `<span>` class SHALL equal exactly `tok-ident`
- **AND** no Pygments short class SHALL be present on the span

### Requirement: The framework SHALL provide a `TokenType` enum [REQ-CODEBLK-004]

- **Boundary**: `api`

`TokenType` SHALL provide `KEYWORD`, `STRING`, `NUMBER`, `COMMENT`, `FUNCTION`, `BUILTIN`, `DECORATOR`, `OPERATOR`, `PUNCTUATION`, and `IDENTIFIER`, with values `kw`, `str`, `num`, `comment`, `fn`, `builtin`, `decorator`, `op`, `punct`, and `ident`. Each value SHALL be the suffix of the emitted `tok-{value}` semantic class.

#### Scenario: [API] TokenType values map to class names

- **WHEN** a `Token` with `TokenType.KEYWORD` and value `"def"` is rendered
- **THEN** the resulting `<span>` class SHALL equal exactly `tok-kw k`
- **AND** every member's semantic class suffix SHALL equal that member's declared value

### Requirement: The framework SHALL provide a `Token` dataclass [REQ-CODEBLK-005]

- **Boundary**: `api`

`Token` SHALL be a frozen dataclass with `type: TokenType` and `value: str` fields. `Token` instances SHALL be immutable and hashable, and SHALL compare equal exactly when both fields are equal. Construction with a non-`TokenType` `type` or a non-`str` `value` SHALL raise `TypeError`; field assignment SHALL raise `dataclasses.FrozenInstanceError`.

#### Scenario: [API] Token immutability and field validation

- **WHEN** a `Token` instance is created from valid fields
- **THEN** an equal `Token` with the same fields SHALL compare equal and hash equal
- **AND** assigning to `type` or to `value` SHALL raise `dataclasses.FrozenInstanceError`
- **AND** constructing a `Token` with a wrongly typed field SHALL raise `TypeError`

### Requirement: The framework SHALL provide a `Lexer` protocol [REQ-CODEBLK-006]

- **Boundary**: `api`

`Lexer` SHALL be a structural protocol with a `name` attribute, optional `aliases` and `file_extensions` attributes, and a `tokenize` method. `tokenize` SHALL return tokens in source order whose concatenated values equal the input code exactly, and SHALL yield no tokens for empty input. A class providing those members SHALL satisfy `Lexer` without inheriting from it.

#### Scenario: [API] A custom lexer satisfies the protocol

- **WHEN** a developer defines a class with `name` `"mydsl"`, `aliases` `("myd",)`, and a `tokenize` method returning `Token` values, then registers an instance
- **THEN** `get_lexer("mydsl")` and `get_lexer("myd")` SHALL return that same instance
- **AND** the concatenated token values SHALL equal the tokenized input exactly

### Requirement: The framework SHALL provide a lexer registry with name, alias, and file-extension lookup [REQ-CODEBLK-007]

- **Boundary**: `api`

`register_lexer`, `get_lexer`, and `list_lexers` SHALL maintain the lexer registry. `get_lexer` SHALL resolve a primary name, alias, or file extension, case-insensitively and with or without a leading dot, and SHALL raise `LexerNotFoundError` when nothing matches. `list_lexers` SHALL return one `LexerInfo` per registered lexer carrying its recorded `source` label.

#### Scenario: [API] Registering a duplicate raises an error

- **WHEN** a developer registers a lexer whose `name` is already registered without `override=True`
- **THEN** the call SHALL raise `ValueError`
- **AND** with `override=True` the existing lexer SHALL be replaced, and subsequent highlighting of previously seen code SHALL reflect the replacing lexer exactly, with no stale cached tokens
- **AND** registering an object that does not satisfy `Lexer` SHALL raise `TypeError`

#### Scenario: [API] Listing registered lexers

- **WHEN** a developer calls `list_lexers()`
- **THEN** the result SHALL contain exactly one `LexerInfo` per registered lexer, sorted by `name` with no duplicates
- **AND** each record SHALL carry the lexer's `name`, `aliases`, `file_extensions`, and recorded `source` label (`builtin` for built-in lexers, `custom` by default, or a caller-supplied label)

### Requirement: The framework SHALL ship built-in lexers for Python, Bash, and TOML [REQ-CODEBLK-008]

- **Boundary**: `api`

The framework SHALL register `PythonLexer`, `BashLexer`, and `TomlLexer` automatically when `webcompy.ui.code_block` is imported. `PythonLexer` SHALL tokenize using the standard library `tokenize` module. Each built-in lexer SHALL return tokens in source order whose concatenated values equal the input code exactly, and SHALL yield no tokens for empty input.

#### Scenario: [API] Python code is tokenized with tokenize

- **WHEN** `PythonLexer().tokenize("def foo(): pass")` is called
- **THEN** the first token SHALL be `Token(TokenType.KEYWORD, "def")` and the third token SHALL be `Token(TokenType.FUNCTION, "foo")`
- **AND** the tokens for `(`, `)`, and `:` SHALL have type `TokenType.PUNCTUATION`

#### Scenario: [API] Bash code is tokenized with regex

- **WHEN** `BashLexer().tokenize("echo $VAR")` is called
- **THEN** the tokens SHALL include `Token(TokenType.BUILTIN, "echo")` and `Token(TokenType.IDENTIFIER, "$VAR")`
- **AND** a braced variable such as `"${PATH}"` SHALL be a single `TokenType.IDENTIFIER` token with the `$` and braces preserved

#### Scenario: [API] TOML code is tokenized with regex

- **WHEN** `TomlLexer().tokenize` is called on a document with a `[section]` header line, a `key` entry, and a `"value"` string
- **THEN** the tokens SHALL include `Token(TokenType.PUNCTUATION, "[")`, `Token(TokenType.KEYWORD, "section")`, and `Token(TokenType.PUNCTUATION, "]")`
- **AND** the tokens SHALL include `Token(TokenType.IDENTIFIER, "key")` and `Token(TokenType.STRING, "\"value\"")`

### Requirement: The framework SHALL provide a Pygments adapter skeleton [REQ-CODEBLK-009]

- **Boundary**: `api`

The framework SHALL provide an optional Pygments adapter exposing `PygmentsLexerWrapper` and `register_pygments_lexer`. The adapter module SHALL NOT be imported by the framework package, and Pygments SHALL NOT be required for the package import or the built-in lexers. `register_pygments_lexer` SHALL accept a Pygments lexer name or class and register a wrapper discoverable through `get_lexer`.

#### Scenario: [API] Pygments is not a hard dependency

- **WHEN** an application imports `webcompy.ui.code_block` without Pygments installed
- **THEN** the import SHALL succeed
- **AND** the built-in lexers SHALL be available through `get_lexer`

#### Scenario: [API] Pygments can be adopted without API changes

- **WHEN** Pygments is installed and an application registers a Pygments lexer under the name `"javascript"` through the adapter
- **THEN** `get_lexer("javascript")` SHALL return a lexer whose tokens map Pygments token kinds to `TokenType` values
- **AND** no change to the `CodeBlock` or `highlight()` API SHALL be required

### Requirement: CodeBlock SHALL support an opt-in copy-to-clipboard action [REQ-CODEBLK-010]

- **Boundary**: `end-user`

`CodeBlock` SHALL accept an optional `copyable: bool = False` prop. When `copyable` is false, it SHALL render only the plain `<pre class="code-block">` block. When true, a `div.code-block-container` SHALL contain a `button.code-block-copy` beside the block; activation SHALL copy the current raw `code` and set that button to its copied state, reverting after a timeout.

#### Scenario: [EndUser] Default CodeBlock omits copy chrome

- **WHEN** `CodeBlock` renders `{"code": "x = 1", "lang": "python"}` without `copyable=True`
- **THEN** no copy button SHALL be rendered and the plain `<pre class="code-block">` output SHALL be unchanged

#### Scenario: [EndUser] Copyable CodeBlock renders button and preserves direct token spans

- **WHEN** `CodeBlock` renders with `copyable=True`
- **THEN** a `button.code-block-copy` outside `<pre>` SHALL be rendered with `type="button"`, `aria-label="Copy code"`, `data-copied="false"`, and text `"Copy"`
- **AND** activating it SHALL copy the exact raw `code` string and display the copied feedback on the button
- **AND** `<code>` SHALL still contain direct `<span class="tok-*">` children with no wrapper inside `<code>`

#### Scenario: [EndUser] Copyable CodeBlock avoids idle reactive state on the button

- **WHEN** a copyable `CodeBlock` renders before any click
- **THEN** the copy button SHALL carry no reactive signal or computed state
- **AND** clicking SHALL update the button node directly to text `"Copied"`, `aria-label="Copied to clipboard"`, and `data-copied="true"`, reverting to the exact initial values after the timeout

## REMOVED Requirements

### Requirement: The framework SHALL provide a `CodeBlock` component
**Reason**: Replaced by refreshed `REQ-CODEBLK-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-001` in ADDED Requirements above.

### Requirement: The framework SHALL provide a `highlight(code, lang)` function
**Reason**: Replaced by refreshed `REQ-CODEBLK-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-002` in ADDED Requirements above.

### Requirement: The framework SHALL emit dual class names for Pygments compatibility
**Reason**: Replaced by refreshed `REQ-CODEBLK-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-003` in ADDED Requirements above.

### Requirement: The framework SHALL provide a `TokenType` enum
**Reason**: Replaced by refreshed `REQ-CODEBLK-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-004` in ADDED Requirements above.

### Requirement: The framework SHALL provide a `Token` dataclass
**Reason**: Replaced by refreshed `REQ-CODEBLK-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-005` in ADDED Requirements above.

### Requirement: The framework SHALL provide a `Lexer` protocol
**Reason**: Replaced by refreshed `REQ-CODEBLK-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-006` in ADDED Requirements above.

### Requirement: The framework SHALL provide a lexer registry with name, alias, and file-extension lookup
**Reason**: Replaced by refreshed `REQ-CODEBLK-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-007` in ADDED Requirements above.

### Requirement: The framework SHALL ship built-in lexers for Python, Bash, and TOML
**Reason**: Replaced by refreshed `REQ-CODEBLK-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-008` in ADDED Requirements above.

### Requirement: The framework SHALL provide a Pygments adapter skeleton
**Reason**: Replaced by refreshed `REQ-CODEBLK-009` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-009` in ADDED Requirements above.

### Requirement: CodeBlock SHALL support an opt-in copy-to-clipboard action
**Reason**: Replaced by refreshed `REQ-CODEBLK-010` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-CODEBLK-010` in ADDED Requirements above.
