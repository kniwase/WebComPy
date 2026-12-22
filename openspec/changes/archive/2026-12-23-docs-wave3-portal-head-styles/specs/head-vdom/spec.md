# Spec Delta

## ADDED Requirements

### Requirement: HeadElement SHALL manage head content as VDOM children [REQ-HEAD-001]

- **Boundary**: `contract`

HeadElement SHALL represent document head content declaratively from shared head state. Generated head HTML SHALL contain title, meta, the hidden-element style, dynamic styles, pre-paint items, and links in that order; scoped styles SHALL form a separate section after the framework stylesheet link. Live-client rendering SHALL insert the same styles into the document head without duplication.

#### Scenario: [Contract] Initial live-client head rendering

- **WHEN** the head renders for the first time in a live client
- **THEN** the document head SHALL contain a style element with id `webcompy-scoped-styles` and text `*[hidden]{display: none;}`
- **AND** it SHALL contain one style element with a `data-webcompy-cid` attribute per registered component with scoped CSS
- **AND** elements already present from server rendering SHALL NOT be duplicated

#### Scenario: [Contract] Server-rendered head and scoped sections

- **WHEN** a page is generated on the server with a non-empty title, meta entries, a dynamic style, a pre-paint script, and a link
- **THEN** the head section SHALL contain the title, meta, hidden-element style, dynamic style, pre-paint script, and link in that order
- **AND** the scoped section SHALL separately contain the component-default style and per-component styles
- **AND** the base element, framework stylesheet link, and runtime scripts SHALL appear outside the head-content section

#### Scenario: [Contract] Pre-paint scripts precede link elements

- **WHEN** dynamic styles, pre-paint scripts, and link elements exist
- **THEN** every dynamic style SHALL precede every pre-paint script
- **AND** every pre-paint script SHALL precede every link element in the generated head HTML

#### Scenario: [Contract] Matching dynamic style text is preserved

- **WHEN** live-client head rendering runs and an existing dynamic style element text already equals the resolved CSS
- **THEN** that element text content SHALL NOT be rewritten

#### Scenario: [Contract] Title updates reach the document title

- **WHEN** the title is set through the app or render context
- **THEN** the document title SHALL equal the new title in a live client
- **AND** generated HTML SHALL contain a title element with the new title when the title is non-empty

### Requirement: App-level head methods SHALL delegate to HeadElement [REQ-HEAD-002]

- **Boundary**: `api`

App, render-context, and document-root head operations SHALL delegate to the single head element and SHALL NOT maintain separate head state. Operations called before a render context exists SHALL be deferred unchanged and applied when the context is created.

#### Scenario: [API] Setting head through the app

- **WHEN** a developer calls `app.set_head` with title, meta, and link entries
- **THEN** the rendered head SHALL reflect exactly those title, meta, and link entries

#### Scenario: [API] Appending a link through the app

- **WHEN** a developer calls `app.append_link` with `rel` set to `stylesheet` and an `href`
- **THEN** a link element with those attributes SHALL appear in the rendered head

### Requirement: Scoped CSS style elements SHALL be children of HeadElement [REQ-HEAD-003]

- **Boundary**: `contract`

Per-component scoped styles SHALL be owned by head rendering in both environments. Missing component style elements SHALL be added once, existing element text for reactive styles SHALL be updated in place, and removed reactive styles SHALL be omitted. Server-rendered scoped output SHALL start with the component-default style.

#### Scenario: [Contract] Registered component styles appear once

- **WHEN** a component with scoped CSS is registered and the head renders
- **THEN** a missing style element for that component SHALL be added to the document head
- **AND** existing scoped style elements SHALL NOT be duplicated on re-render
- **AND** reactive scoped style text SHALL equal the current rendered CSS

### Requirement: HeadElement SHALL handle plugin-provided head content [REQ-HEAD-004]

- **Boundary**: `contract`

Plugin and configuration script descriptors SHALL be placed according to their declared placement in generated HTML. Head placement SHALL put the script inside the head, pre-paint placement SHALL put it in the pre-paint slot, and body placement SHALL put it outside the head.

#### Scenario: [Contract] Plugin head script placement

- **WHEN** a plugin contributes a script descriptor with head placement
- **THEN** the generated HTML head SHALL contain that script element
- **AND** a descriptor with pre-paint placement SHALL appear before link elements in the head

### Requirement: HeadElement SHALL support html_attrs management [REQ-HEAD-005]

- **Boundary**: `api`

HeadElement SHALL own attributes set on the document html element, including reactive values. Setting an attribute SHALL update the html element in generated HTML and in a live client, removing it SHALL delete the attribute, and the resolved attribute mapping SHALL be readable from the head element.

#### Scenario: [API] Setting and removing an html attribute

- **WHEN** a developer sets html attribute `lang` to `ja` through the app
- **THEN** the html element SHALL carry `lang="ja"` in generated HTML and in the live-client DOM
- **AND** removing the attribute SHALL remove `lang` from the html element

### Requirement: HeadElement SHALL support testing via FakeBrowserDOMPort [REQ-HEAD-006]

- **Boundary**: `contract`

Live-client head rendering SHALL be verifiable without a real browser through `FakeBrowserDOMPort`. The fake port SHALL return its document-tree head node for the head selector and SHALL accept appended style children, making injected styles and repeat-render counts observable on that tree.

#### Scenario: [Contract] Fake-port rendering injects head styles

- **WHEN** a test registers a component with scoped CSS, installs the fake port, and renders the head
- **THEN** the fake head node SHALL contain the hidden-element style with text `*[hidden]{display: none;}`
- **AND** it SHALL contain a style element for the component scoped CSS

#### Scenario: [Contract] Fake-port rendering is idempotent

- **WHEN** head rendering runs a second time with unchanged state
- **THEN** the fake head node style child count SHALL be unchanged
- **AND** no duplicate style element SHALL be added

### Requirement: append_script SHALL support pre_paint placement [REQ-HEAD-007]

- **Boundary**: `api`

`append_script` on the app, render context, document root, and head element SHALL accept a `pre_paint` argument defaulting to `False`. Scripts registered with `pre_paint=True` SHALL be emitted synchronously in the generated head after dynamic styles and before link elements.

#### Scenario: [API] Pre-paint script registration through the app

- **WHEN** a developer calls `app.append_script({"type": "text/javascript"}, "early();", pre_paint=True)`
- **THEN** the generated head SHALL place that script after dynamic style elements and before any link element with `rel` set to `stylesheet`
- **AND** a call made before a render context exists SHALL retain `pre_paint=True` when the context is created

## REMOVED Requirements

### Requirement: HeadElement SHALL manage head content as VDOM children

**Reason**: Refreshed to observable generated-HTML and live-client DOM wording; private rendering names, legacy runtime wording, and the vague placement phrase were removed, and exact hidden-element CSS text plus the component-default style were added.
**Migration**: Replaced by REQ-HEAD-001 in the ADDED Requirements of this delta.

### Requirement: HeadElement SHALL replace imperative head methods on AppDocumentRoot

**Reason**: Stale replacement claim corrected: verified app, render-context, and document-root methods remain in place and delegate to the head element, with pre-context calls deferred.
**Migration**: Replaced by REQ-HEAD-002 in the ADDED Requirements of this delta.

### Requirement: Scoped CSS style elements SHALL be children of HeadElement

**Reason**: Refreshed with verified add-once insertion, in-place reactive text update, removed-style omission, and component-default ordering; the nonexistent reconciliation wording was removed.
**Migration**: Replaced by REQ-HEAD-003 in the ADDED Requirements of this delta.

### Requirement: HeadElement SHALL handle plugin-provided head content

**Reason**: Corrected to verified descriptor placement in generated HTML (head, pre-paint slot, or body); plugin scripts are not asserted as live-client head children.
**Migration**: Replaced by REQ-HEAD-004 in the ADDED Requirements of this delta.

### Requirement: HeadElement SHALL support html_attrs management

**Reason**: Refreshed to verified head-element ownership of html attributes, including reactive values and removal.
**Migration**: Replaced by REQ-HEAD-005 in the ADDED Requirements of this delta.

### Requirement: HeadElement SHALL support testing via FakeBrowserDOMPort

**Reason**: Refreshed to observable fake-tree assertions; internal node and rendering-method wording was removed.
**Migration**: Replaced by REQ-HEAD-006 in the ADDED Requirements of this delta.

### Requirement: append_script SHALL support pre_paint placement

**Reason**: Refreshed with the verified `False` default, exact head ordering, and deferred-call preservation of the flag.
**Migration**: Replaced by REQ-HEAD-007 in the ADDED Requirements of this delta.
