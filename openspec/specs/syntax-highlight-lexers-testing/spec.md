# syntax-highlight-lexers-testing Specification

## Purpose

Verification specification for `syntax-highlight-lexers`: each requirement traces exactly one `REQ-LEXER-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests against the lexer registry and built-in lexers, without a browser or network access.

## Requirements

### Requirement: built-in registration verification [TEST-LEXER-001]
- **Traces**: `REQ-LEXER-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; built-in name alias extension lookup equality, repeated import single registration, builtin source label
- **Pass-Criteria**: The traced behavior SHALL hold exactly: names equal `["bash", "python", "toml"]` once each with `source` `"builtin"`; `get_lexer` identity is equal across name, alias, and extension for each built-in (`py`/`python3`/`.py`/`.pyw`, `sh`/`shell`/`zsh`/`.sh`/`.bash`/`.zsh`, `.toml`); re-registration changes no identity.

#### Scenario: Traced requirement 001 holds
- **WHEN** the registry is populated by importing `webcompy.ui.code_block` twice and every listed lookup name is resolved
- **THEN** every stated pass criterion SHALL hold with exact name, source, and identity equality

### Requirement: lexer-not-found error verification [TEST-LEXER-002]
- **Traces**: `REQ-LEXER-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unknown primary name lookup, KeyError subclass identity, available-name error message equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `get_lexer("nonexistent")` raises `LexerNotFoundError`, an instance of `KeyError`, whose string equals `"No lexer registered for 'nonexistent'. Available: bash, python, toml"` when only the built-ins are registered.

#### Scenario: Traced requirement 002 holds
- **WHEN** `get_lexer("nonexistent")` is called against a built-ins-only registry
- **THEN** every stated pass criterion SHALL hold with exact exception type and message equality

### Requirement: lexer info introspection verification [TEST-LEXER-003]
- **Traces**: `REQ-LEXER-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; LexerInfo field set and frozen assignment, per-built-in alias and extension records, name-sorted listing order
- **Pass-Criteria**: The traced behavior SHALL hold exactly: fields are `name`, `aliases`, `file_extensions`, `source`; field assignment raises `FrozenInstanceError`; records equal bash `("sh", "shell", "zsh")`/`(".sh", ".bash", ".zsh")`, python `("py", "python3")`/`(".py", ".pyw")`, toml `()`/`(".toml",)`, all `"builtin"`, in name order.

#### Scenario: Traced requirement 003 holds
- **WHEN** `list_lexers()` records are compared field by field and one record field assignment is attempted
- **THEN** every stated pass criterion SHALL hold with exact record equality

### Requirement: lexer registration override verification [TEST-LEXER-004]
- **Traces**: `REQ-LEXER-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; duplicate registration ValueError, override replacement identity, explicit source label retention, non-lexer and positional source TypeError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: duplicate without `override` raises `ValueError`; with `override=True`, `get_lexer("python")` is the replacement and `source` is `"custom"` or the explicit label verbatim; non-`Lexer` and positional-`source` calls raise `TypeError`.

#### Scenario: Traced requirement 004 holds
- **WHEN** duplicate, override, explicit-source, non-lexer, and positional-source registrations are each attempted
- **THEN** every stated pass criterion SHALL hold with exact exception type, identity, and source equality

### Requirement: token order and round-trip verification [TEST-LEXER-005]
- **Traces**: `REQ-LEXER-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; expression token sequence order, class-name token position, joined-value round-trip equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: token values for `"a + b"` equal `["a", " ", "+", " ", "b"]`; for the class-counter sample the `FUNCTION` token `"Counter"` precedes the `:` token; joining every token `value` equals the input exactly for each built-in lexer sample.

#### Scenario: Traced requirement 005 holds
- **WHEN** each built-in lexer tokenizes its samples and token values are joined in order
- **THEN** every stated pass criterion SHALL hold with exact token sequence and string equality

### Requirement: empty and invalid input verification [TEST-LEXER-006]
- **Traces**: `REQ-LEXER-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; empty input zero tokens, invalid Python whole-input identifier, no-exception tokenization
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `tokenize("")` yields `[]` for Python, Bash, and TOML lexers; `PythonLexer().tokenize("def foo(:")` yields exactly `[Token(TokenType.IDENTIFIER, "def foo(:")]` and raises nothing.

#### Scenario: Traced requirement 006 holds
- **WHEN** empty input is tokenized by all three built-ins and the invalid sample is tokenized by the Python lexer
- **THEN** every stated pass criterion SHALL hold with exact token list equality

### Requirement: bash variable reference verification [TEST-LEXER-007]
- **Traces**: `REQ-LEXER-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bare variable token identity, braced variable token identity, no inner-name token emission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"echo $HOME"` yields `Token(TokenType.IDENTIFIER, "$HOME")` and no token with value `"HOME"`; `"echo ${PATH}"` yields `Token(TokenType.IDENTIFIER, "${PATH}")` and no token with value `"PATH"`.

#### Scenario: Traced requirement 007 holds
- **WHEN** both bash samples are tokenized and token values are inspected exactly
- **THEN** every stated pass criterion SHALL hold with exact token equality

### Requirement: python defined-name verification [TEST-LEXER-008]
- **Traces**: `REQ-LEXER-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; def class async-def name classification, builtin shadowing precedence, trailing newline token boundary, base-class identifier classification
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FUNCTION` values are `["foo"]`, `["Counter", "__init__"]`, `["ChatMessage"]`, `["type"]` for the def, counter, chat, and shadowing samples, with zero `BUILTIN` `"type"`; no token follows the final newline in the event sample; `"Foo"` is `FUNCTION` and `"Bar"` is `IDENTIFIER` in the bases sample.

#### Scenario: Traced requirement 008 holds
- **WHEN** each python sample is tokenized and `FUNCTION` tokens are listed in order
- **THEN** every stated pass criterion SHALL hold with exact token type and value equality

### Requirement: python operator classification verification [TEST-LEXER-009]
- **Traces**: `REQ-LEXER-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; punctuation classification set, operator classification set, sample round-trip equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: for the def sample, tokens 0 and 2 are `KEYWORD` `"def"` and `FUNCTION` `"foo"`, and `"("`, `")"`, `":"` are `PUNCTUATION`; for the index sample, `"="`, `"+"`, `"."` are `OPERATOR`, `"["`, `"]"`, `"("`, `")"`, `","` are `PUNCTUATION`, and joined values equal the input.

#### Scenario: Traced requirement 009 holds
- **WHEN** both python samples are tokenized and each listed token type is compared exactly
- **THEN** every stated pass criterion SHALL hold with exact token type equality

### Requirement: python f-string verification [TEST-LEXER-010]
- **Traces**: `REQ-LEXER-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; f-string literal segment tokens, replacement-field identifier token, f-string round-trip equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `STRING` token values for the f-string sample equal `['f"', "hello ", '"']` in order, `"name"` is `IDENTIFIER`, and joining every token `value` equals the input.

#### Scenario: Traced requirement 010 holds
- **WHEN** the f-string sample is tokenized and `STRING` values are listed in order
- **THEN** every stated pass criterion SHALL hold with exact token value equality

### Requirement: python soft keyword verification [TEST-LEXER-011]
- **Traces**: `REQ-LEXER-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; assignment and loop identifier contexts, match and case statement keyword contexts, literal pattern keyword contexts, builtin type and throwaway underscore classification
- **Pass-Criteria**: The traced behavior SHALL hold exactly: every `"match"` token is `IDENTIFIER` in the assignment, statement-end, and `for`-loop samples; `"match"` and each `"case"` are `KEYWORD` in the match-statement and literal-pattern samples; `"type"` is `BUILTIN` in the call sample and `"_"` is `IDENTIFIER` in the loop sample.

#### Scenario: Traced requirement 011 holds
- **WHEN** each python soft-keyword sample is tokenized and the named tokens are compared exactly
- **THEN** every stated pass criterion SHALL hold with exact token type equality

### Requirement: python decorator position verification [TEST-LEXER-012]
- **Traces**: `REQ-LEXER-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; expression matrix-operator boundary, line-start decorator classification, expression-position no-decorator boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"c = a @ b"` yields zero `DECORATOR` tokens, `"@"` is `OPERATOR`, and `"b"` is `IDENTIFIER`; the line-start sample yields `Token(TokenType.DECORATOR, "property")`.

#### Scenario: Traced requirement 012 holds
- **WHEN** both python samples are tokenized and decorator tokens are counted exactly
- **THEN** every stated pass criterion SHALL hold with exact token type equality

### Requirement: toml datetime verification [TEST-LEXER-013]
- **Traces**: `REQ-LEXER-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; date token with separate trailing comment, full datetime single string token, literal boundary non-extension
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the date sample yields `Token(TokenType.STRING, "2024-01-01")` and a separate `Token(TokenType.COMMENT, "# release date")` with joined values equal to the input; the datetime sample yields exactly one `STRING` token with value `"2024-01-01T10:20:30Z"`.

#### Scenario: Traced requirement 013 holds
- **WHEN** both toml samples are tokenized and date and comment tokens are compared exactly
- **THEN** every stated pass criterion SHALL hold with exact token equality

### Requirement: toml radix integer verification [TEST-LEXER-014]
- **Traces**: `REQ-LEXER-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; hexadecimal literal preservation, octal literal preservation, binary literal preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each of `"0x10"`, `"0o17"`, `"0b101"` appears as a `Token(TokenType.NUMBER, value)` token with the literal preserved verbatim in its own sample.

#### Scenario: Traced requirement 014 holds
- **WHEN** each radix sample is tokenized separately
- **THEN** every stated pass criterion SHALL hold with exact token equality

### Requirement: bash special variable verification [TEST-LEXER-015]
- **Traces**: `REQ-LEXER-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; positional parameter single token, special parameter single tokens, two-digit parameter split boundary
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"$1"` is one `IDENTIFIER` token with no separate `"$"` or `"1"` token; `$`-prefixed identifier values in the special-parameter sample equal `["$$", "$@", "$?", "$#", "$!", "$-", "$*"]` in order; `"$10"` yields `"$1"` then `"0"` as separate tokens.

#### Scenario: Traced requirement 015 holds
- **WHEN** the positional, special-parameter, and two-digit bash samples are tokenized
- **THEN** every stated pass criterion SHALL hold with exact token value equality

### Requirement: bash comment start verification [TEST-LEXER-016]
- **Traces**: `REQ-LEXER-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; embedded hash non-comment boundary, whitespace-preceded trailing comment, joined-value round-trip
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"echo a#b"` yields zero `COMMENT` tokens with joined values equal to the input; `"echo a # b"` yields `Token(TokenType.COMMENT, "# b")` exactly.

#### Scenario: Traced requirement 016 holds
- **WHEN** both bash samples are tokenized and comment tokens are compared exactly
- **THEN** every stated pass criterion SHALL hold with exact token equality
