## MODIFIED Requirements

### Requirement: Single-file HTML bundle emission verification [TEST-SINGLEHTML-001]

- **Traces**: `REQ-SINGLEHTML-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; inline `zip`+`whl`, worker `inline:` bytes, bundled `index.css` and optional `prose.css`, missing bytes error
- **Pass-Criteria**: SHALL hold: emits `["index.html"]` with inline JS, `<style data-webcompy-index-css>` (no `@import url(`), `<style data-webcompy-prose-css>` iff `use_prose_style=True`, ordered `<style data-webcompy-css>`, CDN `index_url`; missing bytes raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture app builds with `--single-file` under `use_prose_style=True`/`False` and renders with missing archive/worker bytes
- **THEN** file lists, HTML markers, manifest fields, decoded bytes, and `WebComPyException` messages SHALL equal expected values exactly
