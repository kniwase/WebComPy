## MODIFIED Requirements

### Requirement: Teleport shall render children under the resolved target node [REQ-TELEPORT-001]

- **Boundary**: `api`

`Teleport` SHALL be importable from `webcompy.elements`, accept a non-empty static string `to` selector and optional `ssr` flag, and at mount SHALL resolve `to` and mount children under that node, retaining `webcompy.css` class names, bindings, and handlers without `webcompy-cid-*` attributes. An empty or non-string `to` SHALL raise `ValueError`.

#### Scenario: [API] Modal content renders under body

- **WHEN** a component renders `Teleport({"to": "body"}, modal_element)` inside a page component
- **THEN** the modal node SHALL be a child of `<body>`
- **AND** the modal SHALL NOT be a descendant of the page root node

#### Scenario: [API] Reactive updates apply at the target

- **WHEN** teleported reactive content bound to a signal changes
- **THEN** the update SHALL apply to the node under the target
- **AND** no duplicate node SHALL appear at the logical position

#### Scenario: [API] Scoped styles and event handlers survive relocation

- **WHEN** a teleported element has `webcompy.css` hashed `.wc-<hash8>` classes and an event handler
- **THEN** the `.wc-<hash8>` classes SHALL remain on the relocated node with zero `webcompy-cid-*` attributes so `@layer app` rules match
- **AND** the handler SHALL fire on the relocated node

#### Scenario: [API] Invalid target selector is rejected at construction

- **WHEN** `to` is an empty string or a non-string value
- **THEN** construction SHALL raise `ValueError`
