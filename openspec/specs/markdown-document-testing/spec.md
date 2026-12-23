# markdown-document-testing Specification

## Purpose

Verification specification for Markdown document requirements: each requirement traces exactly one `REQ-MDDOC-*` requirement to deterministic, environment-independent pass criteria asserting exact metadata, rendered HTML and element-tree, and TOC equality, without wall-clock thresholds.

## Requirements

### Requirement: Flat frontmatter parsing verification [TEST-MDDOC-001]

- **Traces**: `REQ-MDDOC-001`
- **Tier**: tier-1
- **Boundary-Classes**: `api`; valid flat frontmatter metadata and body, absent frontmatter passthrough, colon-less line `WebComPyException`, unterminated block `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: metadata dictionaries, body text, and raised `WebComPyException` outcomes SHALL equal the stated values for valid, absent, colon-less, and unterminated flat frontmatter. Rendered HTML and TOC equality SHALL hold exactly where a document is rendered.

#### Scenario: Traced requirement 001 holds

- **WHEN** documents with valid flat frontmatter, no frontmatter, a colon-less line, and no closing delimiter are loaded
- **THEN** every stated pass criterion SHALL hold with exact metadata and body equality

### Requirement: TOML frontmatter parsing verification [TEST-MDDOC-002]

- **Traces**: `REQ-MDDOC-002`
- **Tier**: tier-1
- **Boundary-Classes**: `api`; nested TOML metadata structure, invalid TOML message in `WebComPyException`, unterminated TOML block `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: metadata SHALL equal `{"title": "Guide", "page": {"order": 2}}` for the nested case, invalid TOML SHALL raise with the TOML message contained in the exception text, and an unterminated block SHALL raise `WebComPyException`. Rendered HTML and TOC equality SHALL hold exactly where a document is rendered.

#### Scenario: Traced requirement 002 holds

- **WHEN** documents with nested TOML, invalid TOML, and no closing delimiter are loaded
- **THEN** every stated pass criterion SHALL hold with exact metadata equality

### Requirement: Markdown document loading and rendering verification [TEST-MDDOC-003]

- **Traces**: `REQ-MDDOC-003`
- **Tier**: tier-1
- **Boundary-Classes**: `api`; document transform and TOC equality, table wrapper placement versus direct rendering, recorded SSR resource reads and unclosed fence rendering, inline script and dangerous destination stripping, block-level script `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: rendered HTML and element trees, table wrapper placement, sequential-transform equivalence, recorded SSR reads, unclosed-fence code content, and TOC tuples SHALL equal the expected values. Inline script and dangerous destinations SHALL produce no script element or dangerous `href`/`src`, and a block-level `<script>` block SHALL raise `WebComPyException`.

#### Scenario: Traced requirement 003 holds

- **WHEN** documents with headings, fenced code, tables, an unclosed fence, inline script, dangerous URLs, and a block-level script block are loaded and the same table is rendered directly
- **THEN** every stated pass criterion SHALL hold with exact HTML, element-tree, and TOC equality

### Requirement: MarkdownDocument result structure verification [TEST-MDDOC-004]

- **Traces**: `REQ-MDDOC-004`
- **Tier**: tier-1
- **Boundary-Classes**: `api`; result field values, `HeadingInfo` document-order TOC tuples, enabled heading-id parity, disabled empty TOC ids
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `content`, `metadata`, and `toc` field values SHALL equal the expected values, TOC entries SHALL equal the expected `HeadingInfo` tuple in document order, and TOC ids SHALL equal heading ids with ids enabled and be empty with ids disabled for headings without an existing `id`. Rendered HTML equality SHALL hold exactly.

#### Scenario: Traced requirement 004 holds

- **WHEN** a frontmatter document with three headings is loaded with heading ids enabled and disabled
- **THEN** every stated pass criterion SHALL hold with exact TOC tuple equality

### Requirement: TOC heading extraction verification [TEST-MDDOC-005]

- **Traces**: `REQ-MDDOC-005`
- **Tier**: tier-1
- **Boundary-Classes**: `api`; document-order heading extraction, level text and id values, interpolated heading text resolution, heading collection inside loop block
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the TOC tuple SHALL equal the expected entries in document order with exact `level`, `text`, and `id` values, including interpolated heading text and headings inside a `{% for %}` block, and rendered HTML equality SHALL hold exactly.

#### Scenario: Traced requirement 005 holds

- **WHEN** documents with nested and interpolated headings are loaded
- **THEN** every stated pass criterion SHALL hold with exact TOC tuple equality

### Requirement: Prose typography preset verification [TEST-MDDOC-006]

- **Traces**: `REQ-MDDOC-006`
- **Tier**: tier-1
- **Boundary-Classes**: `end-user`; prose stylesheet serving and SSG copy, default import absence, `.prose` scoping and layer order, typography margin and overflow declarations, code block layer membership
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `prose.css` is served at `/_webcompy-ui/prose.css`, absent from default imports, scoped under `.prose` in `@layer prose` with layer order `@layer reset, tokens, components, prose, webcompy-scope;`, `.prose pre` margin `var(--space-4) 0`, stated overflow declarations, and code block rules in `@layer components`.

#### Scenario: Traced requirement 006 holds

- **WHEN** the served stylesheets and SSG output are inspected
- **THEN** every stated pass criterion SHALL hold with exact stylesheet-content equality

### Requirement: Heading anchor links verification [TEST-MDDOC-007]

- **Traces**: `REQ-MDDOC-007`
- **Tier**: tier-1
- **Boundary-Classes**: `end-user`; enabled h2 through h6 heading anchor, h1 anchor exclusion, TOC text without anchor marker, default disabled anchors
- **Pass-Criteria**: The traced behavior SHALL hold exactly: enabled anchors SHALL equal one `heading-anchor` child with `href="#{id}"` on each `<h2>`–`<h6>` heading, no anchor on `<h1>`, TOC text exact with no trailing `#`, and no anchors when disabled. Rendered HTML equality SHALL hold exactly.

#### Scenario: Traced requirement 007 holds

- **WHEN** a document with `h1` and `h2` headings is loaded with anchors enabled and by default
- **THEN** every stated pass criterion SHALL hold with exact HTML and TOC equality
