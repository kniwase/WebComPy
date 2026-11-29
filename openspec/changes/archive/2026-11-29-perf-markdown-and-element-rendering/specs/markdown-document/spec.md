# Spec Delta

## MODIFIED Requirements

### Requirement: load_markdown_document shall load, split, and render a Markdown resource

`load_markdown_document(source: str | Path)` SHALL be an async public API exported from `webcompy.template`. It SHALL load the document text via `ResourcePort.load_text` (so SSR reads are recorded for hydration transfer), split frontmatter from the body, render the body with the document transforms (heading id injection, code block replacement, class map injection, opt-in heading permalink anchors, and scrollable table wrapping via `<div class="prose-table-wrapper">` — each overridable via keyword arguments with documentation-oriented defaults, executed in a consolidated traversal producing identical element trees and TOC metadata to sequential transforms), and extract the table of contents. It SHALL return a `MarkdownDocument`. Raw `render_markdown()` and `markdown-conformance` behavior SHALL remain unchanged.

#### Scenario: Loading a document in component setup

- **WHEN** `doc = await load_markdown_document("docs/getting-started.md")` is awaited inside an `async def` component setup
- **THEN** `doc.content` is the rendered element tree, `doc.metadata` holds the frontmatter, and `doc.toc` lists the headings

#### Scenario: Consolidated transforms match sequential transform semantics

- **WHEN** `load_markdown_document()` renders a document containing headings (with duplicates and `{{ }}` interpolations), fenced `python`/`bash` code blocks, `classes` mappings, GFM tables, and `heading_anchors=True`
- **THEN** heading slug deduplication, `CodeBlock` replacement, additive `classes` attributes (excluding synthetic `prose-table-wrapper` divs), wrapped tables, anchor `<a class="heading-anchor">` insertion, and clean `MarkdownDocument.toc` entries SHALL match applying the transforms sequentially

#### Scenario: Tables in document mode are wrapped for horizontal scrolling

- **WHEN** a Markdown document containing a GFM table is loaded with `load_markdown_document`
- **THEN** the rendered `<table>` in `doc.content` SHALL be wrapped in a `<div class="prose-table-wrapper">` container
- **AND** calling `render_markdown()` directly on the same table SHALL continue to emit a bare `<table>` with no wrapper

#### Scenario: SSR resource transfer

- **WHEN** a document is loaded during server-side rendering
- **THEN** the resource read is recorded by `ServerResourcePort` so the browser does not refetch the file during hydration
