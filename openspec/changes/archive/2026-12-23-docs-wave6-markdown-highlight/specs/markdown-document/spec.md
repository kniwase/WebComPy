# Spec Delta

## ADDED Requirements

### Requirement: Flat frontmatter blocks shall parse key-value string metadata [REQ-MDDOC-001]

- **Boundary**: `api`

A document whose first line is exactly `---` SHALL have flat frontmatter ending at the next line exactly `---`. Each non-empty line SHALL parse as `key: value` with surrounding whitespace stripped into string metadata. A line without a colon or a missing closing delimiter SHALL raise `WebComPyException`. The remainder SHALL be the Markdown body.

#### Scenario: [API] Flat frontmatter extraction

- **WHEN** a document starts with `---`, lines `title: Getting Started` and `section: guide`, a closing `---`, and a body
- **THEN** metadata SHALL equal `{"title": "Getting Started", "section": "guide"}` and the body SHALL exclude the block

#### Scenario: [API] Document without frontmatter

- **WHEN** a document's first line is not a frontmatter delimiter
- **THEN** metadata SHALL be empty and the entire source SHALL be the Markdown body

#### Scenario: [API] Malformed flat frontmatter line

- **WHEN** a flat frontmatter block contains a line without a colon
- **THEN** `WebComPyException` SHALL be raised identifying the offending line

#### Scenario: [API] Unterminated flat frontmatter block

- **WHEN** a document starts with `---` and has no closing `---` line
- **THEN** `WebComPyException` SHALL be raised stating the block is unterminated

### Requirement: TOML frontmatter blocks shall parse structured metadata [REQ-MDDOC-002]

- **Boundary**: `api`

A document whose first line is exactly `+++` SHALL have TOML frontmatter ending at the next line exactly `+++`, parsed into structured metadata that may contain nested tables and arrays. Invalid TOML SHALL raise `WebComPyException` including the TOML parse error message. A missing closing delimiter SHALL raise `WebComPyException`.

#### Scenario: [API] TOML frontmatter with nested structures

- **WHEN** a document starts with `+++`, contains `title = "Guide"` and a `[page]` table with `order = 2`, and a closing `+++`
- **THEN** metadata SHALL equal `{"title": "Guide", "page": {"order": 2}}` and the body SHALL exclude the block

#### Scenario: [API] Invalid TOML

- **WHEN** a `+++` frontmatter block is not valid TOML
- **THEN** `WebComPyException` SHALL be raised including the TOML parse error message

#### Scenario: [API] Unterminated TOML frontmatter block

- **WHEN** a document starts with `+++` and has no closing `+++` line
- **THEN** `WebComPyException` SHALL be raised stating the block is unterminated

### Requirement: load_markdown_document shall load, split, and render a Markdown resource [REQ-MDDOC-003]

- **Boundary**: `api`

`load_markdown_document(source)` SHALL asynchronously load text through resource loading, split frontmatter from the body, render the body, apply document transforms, and return a `MarkdownDocument`. Defaults SHALL enable heading ids, code block replacement, and table wrapping; heading anchors SHALL default to off. Direct `render_markdown` SHALL remain unchanged.

#### Scenario: [API] Loading a document in component setup

- **WHEN** `doc = await load_markdown_document("docs/getting-started.md")` is awaited inside an `async def` component setup
- **THEN** `doc.content` SHALL be the rendered element tree, `doc.metadata` SHALL hold the frontmatter, and `doc.toc` SHALL list the headings

#### Scenario: [API] Consolidated transforms match sequential transform semantics

- **WHEN** a document with duplicate headings and `{{ }}` interpolations, fenced `python`/`bash` blocks, `classes` mappings, GFM tables, and `heading_anchors=True` is loaded
- **THEN** slug deduplication, `CodeBlock` replacement, additive `classes`, wrapped tables, anchor insertion, and TOC entries SHALL equal applying the transforms sequentially

#### Scenario: [API] Tables in document mode are wrapped for horizontal scrolling

- **WHEN** a document containing a GFM table is loaded with `load_markdown_document`
- **THEN** the `<table>` in `doc.content` SHALL be wrapped in a `<div class="prose-table-wrapper">` container
- **AND** `render_markdown()` on the same table SHALL continue to emit a bare `<table>` with no wrapper

#### Scenario: [API] SSR resource transfer

- **WHEN** a document is loaded during server-side rendering
- **THEN** the resource read SHALL be recorded for hydration transfer so the browser does not refetch the file during hydration

#### Scenario: [API] Unclosed fenced code block

- **WHEN** a fenced code block has no closing fence
- **THEN** the source from the opening fence to the end of the document SHALL render as one code block and no exception SHALL be raised

#### Scenario: [API] Inline script and dangerous link URLs

- **WHEN** the body contains an inline `<script>` element or a `javascript:`, `data:`, or `vbscript:` link or image destination
- **THEN** no script element and no `href` or `src` carrying the dangerous destination SHALL appear in the rendered tree, and the link text SHALL be preserved

#### Scenario: [API] Block-level script block rejected

- **WHEN** the body is a block-level `<script>` HTML block
- **THEN** `WebComPyException` SHALL be raised stating that `<script>` is not allowed in templates

### Requirement: MarkdownDocument shall bundle content, metadata, and toc [REQ-MDDOC-004]

- **Boundary**: `api`

`load_markdown_document` SHALL return an immutable `MarkdownDocument` with `content`, `metadata`, and `toc`. Each `HeadingInfo` SHALL carry `level` (1–6), resolved `text`, and slug `id`. With heading ids enabled (the default), each TOC `id` SHALL equal the id on the corresponding heading in `content`.

#### Scenario: [API] Result structure

- **WHEN** a document with frontmatter and three headings is loaded
- **THEN** `metadata` SHALL equal the parsed frontmatter, `toc` SHALL have three entries in document order, and each entry's `id` SHALL exist on the corresponding heading element in `content`

#### Scenario: [API] Heading ids disabled

- **WHEN** a document is loaded with heading ids disabled and a heading has no existing `id`
- **THEN** the TOC entry for that heading SHALL have an empty `id`

### Requirement: TOC extraction shall resolve heading text and levels from the element tree [REQ-MDDOC-005]

- **Boundary**: `api`

TOC extraction SHALL traverse the rendered element tree in document order, including fragments, collect `<h1>`–`<h6>` elements, and resolve each heading's text from descendant text with interpolated values resolved. Headings in dynamic subtrees that cannot be inspected at setup time MAY be omitted from the TOC.

#### Scenario: [API] Headings collected in document order

- **WHEN** a document contains an `<h1>`, two `<h2>`s, and an `<h3>` nested in a `{% for %}` block
- **THEN** the TOC SHALL list all resolvable headings in document order with their levels and ids

#### Scenario: [API] Interpolated heading text

- **WHEN** a heading contains `{{ title }}` bound to a value `"Intro"`
- **THEN** the TOC entry's `text` SHALL equal `"Intro"`

### Requirement: A prose typography preset stylesheet shall be provided opt-in [REQ-MDDOC-006]

- **Boundary**: `end-user`

The framework SHALL provide an opt-in `prose.css` typography preset served at `/_webcompy-ui/prose.css` and copied during SSG, and SHALL NOT import it into the default stylesheet, so it is not linked automatically. Its rules SHALL be scoped under `.prose` in `@layer prose` and SHALL reference theme token variables for colors, spacing, and fonts.

#### Scenario: [EndUser] Stylesheet served and copied

- **WHEN** the dev server or SSG output is inspected
- **THEN** `prose.css` SHALL be available at `/_webcompy-ui/prose.css` without being linked automatically

#### Scenario: [EndUser] Scoped and themed rules

- **WHEN** `prose.css` content is inspected
- **THEN** every rule selector SHALL be scoped under `.prose`, the rules SHALL live in `@layer prose`, and color and font values SHALL reference theme token variables

#### Scenario: [EndUser] Wide tables and long inline code stay within container

- **WHEN** a `.prose` article contains a wide `.prose-table-wrapper > table` and long unbroken inline `<code>` spans in a narrow column
- **THEN** `.prose-table-wrapper` SHALL scroll horizontally within the column width (`max-width: 100%; overflow-x: auto;`), inline `<code>` SHALL wrap within the column, and `.prose img` SHALL constrain `max-width: 100%; height: auto;`

#### Scenario: [EndUser] Code blocks have symmetric vertical spacing

- **WHEN** `prose.css` content is inspected
- **THEN** it SHALL contain a `.prose pre` rule setting `margin: var(--space-4) 0`

#### Scenario: [EndUser] Prose layer declared after components

- **WHEN** `prose.css` content is inspected
- **THEN** it SHALL declare `@layer reset, tokens, components, prose, webcompy-scope;` before its `@layer prose` rules

#### Scenario: [EndUser] Code block stylesheet participates in the layer system

- **WHEN** the code block stylesheet is inspected
- **THEN** its rules SHALL be wrapped in `@layer components` so the prose `.prose pre` margin takes precedence over the base `margin: 0`

### Requirement: Document mode SHALL support opt-in clickable heading anchor links without altering TOC text [REQ-MDDOC-007]

- **Boundary**: `end-user`

With `heading_anchors=True`, each `<h2>`–`<h6>` heading carrying an `id` SHALL gain a child anchor `<a class="heading-anchor" href="#{id}">#</a>` styled within `@layer prose`. `<h1>` headings SHALL NOT gain an anchor. TOC text SHALL exclude the anchor text.

#### Scenario: [EndUser] Heading anchor link added without polluting TOC

- **WHEN** `load_markdown_document()` renders `## Reactive Signals` with heading anchors enabled
- **THEN** the rendered `<h2>` SHALL carry `id="reactive-signals"` and a child `<a class="heading-anchor" href="#reactive-signals">`
- **AND** `toc` SHALL record text `"Reactive Signals"` with no trailing `"#"`

#### Scenario: [EndUser] Heading anchors disabled by default

- **WHEN** a document is loaded without `heading_anchors=True`
- **THEN** no rendered heading SHALL contain a `heading-anchor` child

## REMOVED Requirements

### Requirement: Flat frontmatter blocks shall parse key-value string metadata

**Reason**: Replaced by the refreshed `REQ-MDDOC-001` with a Boundary declaration, scenario prefixes, and the unterminated-block contract.
**Migration**: See `REQ-MDDOC-001` in ADDED Requirements above.

### Requirement: TOML frontmatter blocks shall parse structured metadata

**Reason**: Replaced by the refreshed `REQ-MDDOC-002` with a Boundary declaration, scenario prefixes, and the unterminated-block contract.
**Migration**: See `REQ-MDDOC-002` in ADDED Requirements above.

### Requirement: load_markdown_document shall load, split, and render a Markdown resource

**Reason**: Replaced by the refreshed `REQ-MDDOC-003` with a Boundary declaration, scenario prefixes, and verified unclosed-fence and raw-HTML boundaries.
**Migration**: See `REQ-MDDOC-003` in ADDED Requirements above.

### Requirement: MarkdownDocument shall bundle content, metadata, and toc

**Reason**: Replaced by the refreshed `REQ-MDDOC-004` with a Boundary declaration, scenario prefixes, and the heading-ids-disabled empty-id contract.
**Migration**: See `REQ-MDDOC-004` in ADDED Requirements above.

### Requirement: TOC extraction shall resolve heading text and levels from the element tree

**Reason**: Replaced by the refreshed `REQ-MDDOC-005` with a Boundary declaration and scenario prefixes.
**Migration**: See `REQ-MDDOC-005` in ADDED Requirements above.

### Requirement: A prose typography preset stylesheet shall be provided opt-in

**Reason**: Replaced by the refreshed `REQ-MDDOC-006` with a Boundary declaration, scenario prefixes, and overflow containment stated without vague wording or private symbols.
**Migration**: See `REQ-MDDOC-006` in ADDED Requirements above.

### Requirement: Document mode SHALL support opt-in clickable heading anchor links without altering TOC text

**Reason**: Replaced by the refreshed `REQ-MDDOC-007` with a Boundary declaration, scenario prefixes, and the disabled-by-default contract.
**Migration**: See `REQ-MDDOC-007` in ADDED Requirements above.
