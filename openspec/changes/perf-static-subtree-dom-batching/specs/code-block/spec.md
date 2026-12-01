# Spec Delta

## MODIFIED Requirements

### Requirement: The framework SHALL provide a `CodeBlock` component

The framework SHALL provide a `webcompy.ui.code_block.CodeBlock` component that accepts `code: str | Signal[str]` and `lang: str` props and renders the code inside `<pre><code class="language-{lang}">...</code></pre>`, with the code tokenized into `<span class="...">` elements by the registered lexer for `lang`. Each token span SHALL be rendered as a direct child of the `<code>` element: a `<span>` with class `tok-{type}` plus the Pygments short class when one exists, containing the token text as a text node. No intermediate wrapper element SHALL exist between `<code>` and the token spans, and token text SHALL always be HTML-escaped when serialized or rendered. When `code` is a static string, the component MAY materialize the escaped `<span class="tok-*">` children through the framework's static-subtree DOM batching mechanism keyed by `(lexer_registry_generation, lang, code)` (never via `raw_html()` wrapper injection), while preserving lazy `._children` parity with direct `Element("span", ...)` children on inspection and clearing/invalidating whenever `register_lexer(..., override=True)` or `reset_lexer_registry()` runs. When `code` is a `Signal`, the spans SHALL be re-rendered from a reactive token list derived from the signal's current value. When the code is empty, the component SHALL render no token spans regardless of the language. When the language is unknown or tokenization produces no tokens (and the code is non-empty), the component SHALL render a single `<span class="tok-ident">` element containing the escaped code.

#### Scenario: Rendering a static code block
- **WHEN** a component template includes `CodeBlock({"code": "def foo(): pass", "lang": "python"})`
- **THEN** the rendered HTML SHALL contain `<pre><code class="language-python">`
- **AND** the `<code>` element's childNodes SHALL be the `<span class="tok-*">` token spans themselves, with no wrapper element in between and all `<`, `>`, `&`, `"` characters escaped
- **AND** inspecting `_children` on the `<code>` element SHALL expose matching `Element("span", ...)` instances with `TextElement` children
- **AND** the rendered HTML SHALL be identical between SSR and CSR

#### Scenario: Rendering a dynamic code block
- **WHEN** `CodeBlock` receives `code: Signal[str]` and the signal's value is updated after initial render
- **THEN** the displayed highlighted content SHALL update to reflect the new value
- **AND** the update SHALL happen in pure Python (no client-side JavaScript required)
- **AND** the spans SHALL be re-rendered from a reactive list derived from the signal's value

#### Scenario: Unknown language falls back to a single tok-ident span
- **WHEN** `CodeBlock` receives `lang: "nonexistent-language"` and a non-empty `code`
- **THEN** the `<code>` element SHALL contain a single direct child `<span class="tok-ident">` with the escaped code as its text content
- **AND** the component SHALL NOT raise `LexerNotFoundError`
- **AND** the same fallback SHALL apply when a registered lexer returns no tokens for the given code

#### Scenario: Empty code renders no token spans
- **WHEN** `CodeBlock` receives an empty `code` string
- **THEN** the `<code>` element SHALL have no children
- **AND** this SHALL hold even when the language is unknown

#### Scenario: Hydration adopts prerendered token spans
- **WHEN** a server-rendered code block is hydrated in the browser
- **AND** the client-side tokenization matches the prerendered content
- **THEN** the prerendered `<pre>` / `<code>` and token span nodes SHALL be adopted (neither removed nor recreated)
- **AND** their text SHALL NOT be rewritten when it already matches

#### Scenario: Static code block cache invalidates when lexer registry changes
- **WHEN** a static `CodeBlock` renders code for a language and then `register_lexer(..., override=True)` or `reset_lexer_registry()` runs
- **THEN** subsequent `CodeBlock` renders SHALL use a fresh static template identity reflecting the updated lexer rather than reusing stale cached token HTML or `<template>` clones

### Requirement: CodeBlock SHALL support an opt-in copy-to-clipboard action

`webcompy.ui.code_block.CodeBlock` SHALL accept an optional `copyable: bool = False` prop. When `copyable` is `False` (default), the component SHALL preserve its existing `<pre><code class="language-{lang}">...</code></pre>` DOM output unchanged. When `copyable` is `True`, the component SHALL render a wrapper containing an accessible copy button (`type="button"`, `class="code-block-copy"`, `aria-label="Copy code"`, `data-copied="false"`, text `"Copy"`) alongside the `<pre><code class="language-{lang}">...</code></pre>` block without allocating reactive `Signal` or `Computed` instances for unclicked copy buttons; activating the button in the browser SHALL copy the raw `code` string via `navigator.clipboard` and directly update the button DOM node to provide brief visual/accessible feedback (`"Copied"`, `aria-label="Copied to clipboard"`, `data-copied="true"` before reverting after timeout), while keeping `<span class="tok-*">` elements as direct children of `<code>`.

#### Scenario: Default CodeBlock omits copy chrome
- **WHEN** `CodeBlock({"code": "x = 1", "lang": "python"})` renders without `copyable=True`
- **THEN** no copy button is rendered and existing SSR/CSR markup expectations remain unchanged

#### Scenario: Copyable CodeBlock renders button and preserves direct token spans

- **WHEN** `CodeBlock({"code": "x = 1", "lang": "python", "copyable": True})` renders
- **THEN** an accessible copy button is rendered outside `<pre>` and clicking it copies `"x = 1"` while displaying copied feedback
- **AND** `<code>` still contains direct `<span class="tok-*">` children with no intermediate wrapper inside `<code>`

#### Scenario: Copyable CodeBlock avoids allocating idle reactive signals

- **WHEN** `CodeBlock({"code": "x = 1", "lang": "python", "copyable": True})` renders
- **THEN** the copy button (`aria-label="Copy code"`, `data-copied="false"`, `"Copy"`) SHALL render with zero `Signal` or `Computed` callbacks registered on the unclicked button
- **AND** clicking the button SHALL update the button DOM node directly to `"Copied"`, `aria-label="Copied to clipboard"`, `data-copied="true"` before reverting after the timeout
