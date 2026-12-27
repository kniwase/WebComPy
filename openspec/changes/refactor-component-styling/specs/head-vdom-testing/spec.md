## MODIFIED Requirements

### Requirement: Head content and scoped split verification [TEST-HEAD-001]

- **Traces**: `REQ-HEAD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; generated head section ordering, layered `<style data-webcompy-css>` placement, fake-port live-client non-duplication, matching-style text preservation + title sync
- **Pass-Criteria**: SHALL hold: generated head order equals title, meta, hidden style, dynamic style, pre-paint items, links; the layered style section follows the framework stylesheet link and starts with the component-default style.

#### Scenario: Traced requirement 001 holds

- **WHEN** generated HTML and a fake-port live-client head are produced for the same head state
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** A fake-port head contains the hidden style and `<style data-webcompy-css>` once; matching dynamic text is unchanged; a set title equals the document title.

### Requirement: Scoped style ownership verification [TEST-HEAD-003]

- **Traces**: `REQ-HEAD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `<style data-webcompy-css>` single rule insertion, repeat-render zero duplicates, hydration adoption, server default-style prefix
- **Pass-Criteria**: SHALL hold exactly: each referenced `webcompy.css` rule ID is inserted once in `<style data-webcompy-css>`, re-renders and hydration add zero duplicates, and server layered output starts with the component-default style.

#### Scenario: Traced requirement 003 holds

- **WHEN** head rendering runs repeatedly across initial SSR, hydration, and subsequent CSR renders
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fake-port head rendering verification [TEST-HEAD-006]

- **Traces**: `REQ-HEAD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; fake-port initial style injection, `<style data-webcompy-css>` presence, repeated unchanged render idempotency
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake head node contains text `*[hidden]{display: none;}` and `<style data-webcompy-css>` for referenced `webcompy.css` rules after one render; a second unchanged render leaves the style child count equal with zero duplicates.

#### Scenario: Traced requirement 006 holds

- **WHEN** head rendering runs twice against `FakeBrowserDOMPort` with unchanged state
- **THEN** every stated pass criterion SHALL hold with exact value equality
