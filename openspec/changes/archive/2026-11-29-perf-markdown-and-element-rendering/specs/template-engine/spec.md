# Spec Delta

## ADDED Requirements

### Requirement: DefaultMarkdownParser segment rendering shall use a bounded LRU cache

When `render_markdown()` processes a plain Markdown segment using the built-in stateless `DefaultMarkdownParser` (`type(parser) is DefaultMarkdownParser`), it SHALL consult and populate a bounded LRU HTML-segment cache keyed by normalized segment text (covering rendered HTML with directive paragraphs stripped) so repeated renders of identical static Markdown skip redundant CommonMark parsing. Custom or subclassed `MarkdownPort` implementations SHALL bypass this cache completely, and `webcompy.template._cache.clear_cache()` SHALL clear both template AST caches and Markdown HTML caches.

#### Scenario: Repeated DefaultMarkdownParser renders hit cached HTML output
- **WHEN** `render_markdown()` renders the same plain Markdown document twice using `DefaultMarkdownParser`
- **THEN** the rendered element structure SHALL be identical on both calls
- **AND** the second render SHALL reuse the cached parsed HTML without invoking `DefaultMarkdownParser.render` a second time
- **AND** calling `clear_cache()` SHALL evict the cached entry

#### Scenario: Custom MarkdownPort implementations bypass the HTML segment cache
- **WHEN** a custom `MarkdownPort` implementation (not `DefaultMarkdownParser`) is provided via `MARKDOWN_PORT_KEY`
- **AND** `render_markdown()` is called twice with identical Markdown input
- **THEN** the custom parser's `render()` method SHALL be invoked on every call without returning stale cached output
