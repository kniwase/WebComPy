# code-block-testing Specification

## Purpose

Verification specification for `code-block`: each requirement traces exactly one `REQ-CODEBLK-*` requirement to deterministic pass criteria with exact span and class equality. `TEST-CODEBLK-001` and `TEST-CODEBLK-010` are tier-2 because prerendered-DOM hydration adoption and a real browser clipboard write require the Direct Pyodide browser harness; the remaining checks are tier-1 in-process with fake ports and renderers, without a browser or network access. No pass criterion uses a wall-clock threshold or a coverage percentage.

## Requirements

### Requirement: CodeBlock rendering verification [TEST-CODEBLK-001]

- **Traces**: `REQ-CODEBLK-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: end-user; static/signal spans, escaping, empty, fallback, hydration, invalidation
- **Pass-Criteria**: SHALL hold exactly: `pre`/`code` classes equal `code-block`/`language-{lang}`; child span classes/texts equal `highlight()` spans; empty yields no children; unknown/zero-token yields one `tok-ident` span; signal, hydration, and post-override renders equal their exact expected spans, prerendered nodes adopted.

#### Scenario: Traced requirement 001 holds

- **WHEN** a server-rendered `CodeBlock` is hydrated in the browser harness, then rendered with static, signal-updated, empty, and unknown-language inputs before and after a lexer override
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: highlight function verification [TEST-CODEBLK-002]

- **Traces**: `REQ-CODEBLK-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; known/unknown/zero-token/empty inputs, HTML escaping
- **Pass-Criteria**: SHALL hold exactly: `highlight("print('hi')", "python")` span classes equal `tok-builtin nb`, `tok-punct p`, `tok-str s`, `tok-punct p` with texts `print`, `(`, `'hi'`, `)`, HTML-special chars escaped; unknown/zero-token equals one escaped `tok-ident` span, no `LexerNotFoundError`; empty equals `""`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `highlight()` is called in-process with known, unknown, zero-token, and empty inputs containing HTML-special characters
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Dual token class verification [TEST-CODEBLK-003]

- **Traces**: `REQ-CODEBLK-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user; types with/without Pygments short class, `CodeBlock` versus `highlight()`
- **Pass-Criteria**: SHALL hold exactly: keyword span class equals `tok-kw k`; string equals `tok-str s`; function equals `tok-fn nf`; identifier equals `tok-ident` alone; `CodeBlock` span classes equal `highlight()` classes in order.

#### Scenario: Traced requirement 003 holds

- **WHEN** keyword, string, function, and identifier tokens are rendered through both `CodeBlock` and `highlight()` in-process
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: TokenType enum verification [TEST-CODEBLK-004]

- **Traces**: `REQ-CODEBLK-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; ten members, declared values, suffix derivation
- **Pass-Criteria**: SHALL hold exactly: member values equal `kw`, `str`, `num`, `comment`, `fn`, `builtin`, `decorator`, `op`, `punct`, `ident` in order; rendered `KEYWORD` span class equals `tok-kw k`; every semantic suffix equals its declared value.

#### Scenario: Traced requirement 004 holds

- **WHEN** every `TokenType` member is enumerated in-process and each type is rendered through `highlight()` via a stub lexer
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Token dataclass verification [TEST-CODEBLK-005]

- **Traces**: `REQ-CODEBLK-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; equality/hash, assignment rejection, typed-field rejection
- **Pass-Criteria**: SHALL hold exactly: equal-field `Token`s compare and hash equal; differing-field `Token`s compare unequal; `type`/`value` assignment raises `dataclasses.FrozenInstanceError`; wrongly typed fields raise `TypeError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Token` instances are constructed, compared, hashed, mutated, and constructed with invalid field types in-process
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Lexer protocol verification [TEST-CODEBLK-006]

- **Traces**: `REQ-CODEBLK-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; structural conformance, name/alias identity, concatenation, empty
- **Pass-Criteria**: SHALL hold exactly: `register_lexer` accepts the structurally conforming instance; `get_lexer("mydsl")` and `get_lexer("myd")` are that identical instance; concatenated token values equal the input; empty input yields no tokens.

#### Scenario: Traced requirement 006 holds

- **WHEN** a custom lexer class with name, alias, and `tokenize` is registered and queried by name and alias in-process
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Lexer registry verification [TEST-CODEBLK-007]

- **Traces**: `REQ-CODEBLK-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; duplicate/override, lookup forms, listing, cache invalidation
- **Pass-Criteria**: SHALL hold exactly: duplicate raises `ValueError` unless `override=True`, which replaces it; non-`Lexer` raises `TypeError`; name/alias/`.py`/`py`/`PY` return the identical lexer, unknown raises `LexerNotFoundError`; listing equals records with exact `source` labels; post-override spans equal replacement spans.

#### Scenario: Traced requirement 007 holds

- **WHEN** lexers are registered, duplicated, overridden, and looked up by every key form in-process, then `list_lexers()` and highlighting are exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Built-in lexers verification [TEST-CODEBLK-008]

- **Traces**: `REQ-CODEBLK-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; Python/Bash/TOML tokens, round-trip
- **Pass-Criteria**: SHALL hold exactly: Python yields `KEYWORD` `"def"` first, `FUNCTION` `"foo"` third, `(`, `)`, `:` as `TokenType.PUNCTUATION`; Bash yields `BUILTIN` `"echo"`, `IDENTIFIER` `"$VAR"`, `IDENTIFIER` `"${PATH}"`; TOML yields `PUNCTUATION` `"["`, `KEYWORD` `"section"`, `PUNCTUATION` `"]"`, `IDENTIFIER` `"key"`, `STRING` `"value"`; values round-trip.

#### Scenario: Traced requirement 008 holds

- **WHEN** the three built-in lexers tokenize the stated Python, Bash, and TOML inputs in-process after package import
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Pygments adapter verification [TEST-CODEBLK-009]

- **Traces**: `REQ-CODEBLK-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; import isolation, adapter registration, token-kind mapping
- **Pass-Criteria**: SHALL hold exactly: fresh import leaves the adapter unloaded and returns built-in `python`/`bash`/`toml` lexers; a wrapper over a fake Pygments lexer yields `KEYWORD` `"def"`, `FUNCTION` `"f"`, `STRING` `"hi"` exactly; registering `"javascript"` makes `get_lexer("javascript")` return that wrapper.

#### Scenario: Traced requirement 009 holds

- **WHEN** the package is imported in a fresh in-process interpreter and the adapter wraps a fake Pygments lexer and registers it by name
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Copyable CodeBlock verification [TEST-CODEBLK-010]

- **Traces**: `REQ-CODEBLK-010`
- **Tier**: `tier-2`
- **Boundary-Classes**: end-user; default/copyable, clipboard, feedback
- **Pass-Criteria**: SHALL hold exactly: default: no `button`; copyable button equals `type="button"`, `class="code-block-copy"`, `aria-label="Copy code"`, `data-copied="false"`, text `"Copy"`, no reactive state; click copies exact raw code to clipboard and sets `"Copied"`, `"Copied to clipboard"`, `"true"`, reverting after reset; `code` spans stay direct `tok-*`.

#### Scenario: Traced requirement 010 holds

- **WHEN** default and copyable `CodeBlock` values are rendered in the browser harness, the copy button is activated for static and signal code, and the scheduled reset is driven to completion
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: CodeBlock cls and part cls_* styling verification [TEST-CODEBLK-011]

- **Traces**: `REQ-CODEBLK-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `cls`/`cls_pre`/`cls_copy` under `copyable=False` and `True`, static/`CssClass`/reactive `ClassValue`, `RenderContext` collection, `class_name` `TypeError`
- **Pass-Criteria**: SHALL hold: `cls` targets `<pre>` or container `<div>` after defaults; `cls_pre`/`cls_copy` target `<pre>`/button; `CssClass` registers; `class_name`/`class_*` raise `TypeError`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `CodeBlock` renders under `copyable=False` and `copyable=True` with static, `CssClass`, and reactive `cls`, `cls_pre`, and `cls_copy`, and with legacy `class_name`
- **THEN** element class lists, reactive updates, `RenderContext` rule collection, and `TypeError` rejection SHALL hold
