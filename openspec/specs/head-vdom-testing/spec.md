# head-vdom-testing Specification

## Purpose

Verification specification for `head-vdom`: each requirement traces exactly one `REQ-HEAD-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython tests using generated HTML assertions and `FakeBrowserDOMPort`, without a real browser or network access.

## Requirements

### Requirement: Head content and scoped split verification [TEST-HEAD-001]

- **Traces**: `REQ-HEAD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; generated head section ordering, layered `<style data-webcompy-css>` placement, fake-port live-client non-duplication, matching-style text preservation + title sync
- **Pass-Criteria**: SHALL hold: generated head order equals title, meta, hidden style, dynamic style, pre-paint items, links; the layered style section follows the framework stylesheet link and starts with the component-default style.

#### Scenario: Traced requirement 001 holds

- **WHEN** generated HTML and a fake-port live-client head are produced for the same head state
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** A fake-port head contains the hidden style and `<style data-webcompy-css>` once; matching dynamic text is unchanged; a set title equals the document title.

### Requirement: Head delegation verification [TEST-HEAD-002]

- **Traces**: `REQ-HEAD-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `set_head` title/meta/link entries, `append_link` attributes, pre-context deferred application
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `set_head` title, meta, and link entries appear verbatim in the rendered head; an appended link appears with its given attributes; a call made before a render context exists takes effect unchanged on context creation.

#### Scenario: Traced requirement 002 holds

- **WHEN** head operations are issued through the app before and after render-context creation
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Scoped style ownership verification [TEST-HEAD-003]

- **Traces**: `REQ-HEAD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `<style data-webcompy-css>` single rule insertion, repeat-render zero duplicates, hydration adoption, server default-style prefix
- **Pass-Criteria**: SHALL hold exactly: each referenced `webcompy.css` rule ID is inserted once in `<style data-webcompy-css>`, re-renders and hydration add zero duplicates, and server layered output starts with the component-default style.

#### Scenario: Traced requirement 003 holds

- **WHEN** head rendering runs repeatedly across initial SSR, hydration, and subsequent CSR renders
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Plugin script placement verification [TEST-HEAD-004]

- **Traces**: `REQ-HEAD-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; head-placed script descriptor, pre-paint slot before links, body-placed script exclusion from head
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a head-placement descriptor script element is inside the generated head; a pre-paint descriptor appears before every link element in the head; a body-placement descriptor is absent from the head section.

#### Scenario: Traced requirement 004 holds

- **WHEN** plugin descriptors with head, pre-paint, and body placement are included in one generated page
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Html attribute management verification [TEST-HEAD-005]

- **Traces**: `REQ-HEAD-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static attribute set, reactive attribute update, attribute removal, resolved mapping read-back
- **Pass-Criteria**: The traced behavior SHALL hold exactly: setting `lang` to `ja` yields `lang="ja"` on the generated and fake-port html elements; a reactive value change updates the attribute; removal deletes it; the resolved mapping read back equals the set values.

#### Scenario: Traced requirement 005 holds

- **WHEN** html attributes are set, reactively changed, read back, and removed through the app
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fake-port head rendering verification [TEST-HEAD-006]

- **Traces**: `REQ-HEAD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; fake-port initial style injection, `<style data-webcompy-css>` presence, repeated unchanged render idempotency
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the fake head node contains text `*[hidden]{display: none;}` and `<style data-webcompy-css>` for referenced `webcompy.css` rules after one render; a second unchanged render leaves the style child count equal with zero duplicates.

#### Scenario: Traced requirement 006 holds

- **WHEN** head rendering runs twice against `FakeBrowserDOMPort` with unchanged state
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Pre-paint script placement verification [TEST-HEAD-007]

- **Traces**: `REQ-HEAD-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default `pre_paint=False`, explicit `pre_paint=True` head slot, deferred pre-context `pre_paint=True` retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the default `pre_paint` value is `False`; with `True` the script position is after every dynamic style and before every link element; a deferred pre-context call retains `True` in the generated head.

#### Scenario: Traced requirement 007 holds

- **WHEN** scripts are registered with default, explicit `pre_paint=True`, and deferred calls
- **THEN** every stated pass criterion SHALL hold with exact value equality
