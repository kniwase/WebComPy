# Delta for virtual-dom

## MODIFIED Requirements

### Requirement: ServerDOMPort shall resolve a documented CSS selector subset against the completed document tree [REQ-VDOM-012]

- **Boundary**: `contract`

`query_selector(selector)` SHALL return the first match in the attached tree, or `None` if unmatched or unattached. Supported: type, `.class`, `#id`, compounds, descendant/`>` combinators, comma groups. Unsupported syntax SHALL raise `ValueError` even when unattached. Type matching is ASCII case-insensitive; class/ID matching is case-sensitive. `get_element_by_id` SHALL always return `None` unconditionally.

#### Scenario: [Contract] Id selector resolves against completed scaffold

- **WHEN** the assembled virtual document contains `<div id="footer-root">` outside the app subtree and `query_selector("#footer-root")` is called after assembly completes
- **THEN** the returned node SHALL be that `div`
- **AND** the node graph SHALL be unchanged by the query

#### Scenario: [Contract] Descendant combinator matches in document order

- **WHEN** the document contains two elements matching `.menu-host`, one nested inside the other
- **THEN** `query_selector(".wrapper .menu-host")` SHALL return the node first in depth-first document order among matches

#### Scenario: [Contract] Child combinator restricts direct parentage

- **WHEN** an element `.a` has a direct child `.b` and a deeper descendant `.b`
- **THEN** `query_selector(".a > .b")` SHALL return the first node whose parent satisfies the direct child relation

#### Scenario: [Contract] Unsupported syntax raises ValueError

- **WHEN** `query_selector("input[type=text]")` is called
- **THEN** a `ValueError` SHALL be raised
- **AND** no partial match SHALL be returned

#### Scenario: [Contract] Class matching is case-sensitive while tag matching is not

- **WHEN** the document contains `<span class="Foo">` and `query_selector(".Foo")` is called
- **THEN** the returned node SHALL be that `span`
- **WHEN** `query_selector(".foo")` is called against the same document
- **THEN** `None` SHALL be returned
- **WHEN** `query_selector("SECTION.Foo")` is called against a document containing `<section class="Foo">`
- **THEN** the `section` SHALL match

#### Scenario: [Contract] No attached document returns None

- **WHEN** `query_selector("body")` is called on a standalone `ServerDOMPort` with no assembled document
- **THEN** `None` SHALL be returned

#### Scenario: [Contract] get_element_by_id returns None unconditionally

- **WHEN** `get_element_by_id("target")` is called on a `ServerDOMPort` with or without an assembled document
- **THEN** `None` SHALL be returned unconditionally

#### Scenario: [Contract] Comment nodes participate as boundary siblings only

- **WHEN** a query resolves over a subtree containing comment nodes between element children
- **THEN** comments SHALL never be returned as matches
- **AND** they SHALL NOT prevent matching of adjacent element children
