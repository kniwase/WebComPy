## ADDED Requirements

### Requirement: Hydration adoption shall claim only unclaimed prerendered nodes [REQ-ELEM-047]

- **Boundary**: `contract`

Hydration adoption and node initialization SHALL reuse a prerendered DOM node only when it has not already been claimed by the framework. Already-claimed prerendered siblings SHALL remain attached and untouched at their existing DOM position while a newly mounted node is created instead, and the prerendered-origin marker SHALL remain preserved on adopted nodes.

#### Scenario: [Contract] Empty-to-nonempty sibling switch preserves an adopted prerendered sibling

- **WHEN** an earlier sibling conditional container starts empty alongside a later sibling whose prerendered element is adopted during hydration, and the earlier conditional then transitions to render an element
- **THEN** the newly rendered element SHALL be created as a separate DOM node and inserted before the sibling
- **AND** the already-adopted prerendered sibling SHALL remain attached and unchanged with its original content and ownership

#### Scenario: [Contract] Leaf and Teleport initialization skip already-adopted prerendered siblings

- **WHEN** an element, text, line-break, raw-HTML, or Teleport node initializes or hydrates at a DOM index already holding an adopted prerendered node
- **THEN** the already-adopted node SHALL NOT be re-adopted or removed
- **AND** the prerendered-origin marker on the already-adopted node SHALL remain set
