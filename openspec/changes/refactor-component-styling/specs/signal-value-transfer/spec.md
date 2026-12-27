## MODIFIED Requirements

### Requirement: Per-instance transfer identity [REQ-SIGXFER-005]

- **Boundary**: `contract`

Each component instance SHALL be assigned an internal hydration transfer id of the form `<component_hash>#<ordinal>`, where `<component_hash>` is the MD5 hex digest of the component name (replacement deferred) and `ordinal` is a per-render creation-order counter per component name starting at `0`, assigned before setup runs. Server collection and browser restoration SHALL both key by this internal id without stamping `webcompy-cid-*` DOM attributes.

#### Scenario: [Contract] Two instances restore their own values

- **WHEN** SSR renders two instances of component `Counter` with `use_state("count", ...)` values `1` and `2` in creation order and the browser hydrates the same tree
- **THEN** the first-created `Counter` instance SHALL restore `1` and the second-created `Counter` instance SHALL restore `2`

#### Scenario: [Contract] Transfer identity does not alter scoped CSS attributes

- **WHEN** a component styled with `webcompy.css` is rendered
- **THEN** its DOM node SHALL NOT carry any `webcompy-cid-*` attribute and its hashed `.wc-<hash8>` classes SHALL remain unaffected by transfer ordinals

#### Scenario: [Contract] Fallback to the bare component id without a render context

- **WHEN** a component is constructed without an active render context, as in a unit test constructing components directly
- **THEN** its internal transfer id SHALL omit any ordinal suffix
