# Delta Specification: ssg-via-ssr

## ADDED Requirements

### Requirement: Scoped CSS insertion preserves @layer cascade order in single-file mode
In `single_file=True` mode, `webcompy_server/_html.py` SHALL insert `scoped_styles_html` immediately after `<style data-webcompy-index-css>...</style>` instead of asserting the presence of an external `<link>` tag, preserving CSS `@layer` cascade precedence.

#### Scenario: Application with scoped CSS builds cleanly in single-file mode
- **WHEN** `webcompy generate --single-file` renders an application containing components with scoped CSS
- **THEN** `_html.py` does not raise `AssertionError` and places `scoped_styles_html` directly after `<style data-webcompy-index-css>...</style>`
