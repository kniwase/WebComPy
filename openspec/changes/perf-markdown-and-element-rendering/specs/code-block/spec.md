# Spec Delta

## MODIFIED Requirements

### Requirement: The framework SHALL provide a lexer registry with name, alias, and file-extension lookup

The framework SHALL provide `register_lexer(lexer)`, `get_lexer(name)`, and `list_lexers()` functions. `get_lexer` SHALL look up the requested name as (in order) a primary name, an alias, or a file extension. `list_lexers` SHALL return a list of `LexerInfo` records. Static highlighting tokenization (`CodeBlock` and `highlight()`) MAY memoize tokenized sequences in a bounded LRU cache for repeated code snippets; any cache SHALL be keyed by a lexer-registry generation counter that advances whenever `register_lexer(...)` (including `override=True`) or `reset_lexer_registry()` mutates the registry so newly registered or overridden lexers take effect immediately.

#### Scenario: Registering a duplicate raises an error

- **WHEN** a developer calls `register_lexer(SomeLexer())` and another lexer with the same `name` is already registered
- **THEN** the call SHALL raise `ValueError`
- **UNLESS** `register_lexer(lexer, override=True)` is used, in which case the existing lexer is replaced
- **AND** subsequent highlighting via `CodeBlock` or `highlight()` on previously seen code for that language SHALL reflect the overriding lexer rather than returning stale cached tokens

#### Scenario: Listing registered lexers

- **WHEN** a developer calls `list_lexers()`
- **THEN** the function SHALL return a list of `LexerInfo` records with the name, aliases, file extensions, and source ("builtin", "pygments", or "custom") of every registered lexer
