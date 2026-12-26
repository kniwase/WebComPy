## MODIFIED Requirements

### Requirement: HeadElement SHALL manage head content as VDOM children [REQ-HEAD-001]

- **Boundary**: `contract`

HeadElement SHALL represent document head content declaratively from shared head state. Generated head HTML SHALL contain title, meta, the hidden-element style, dynamic styles, pre-paint items, and links in that order; collected `<style data-webcompy-css>` Critical CSS SHALL appear after the framework stylesheet link. Live-client rendering SHALL adopt or insert styles without duplication.

#### Scenario: [Contract] Initial live-client head rendering

- **WHEN** the head renders for the first time in a live client
- **THEN** the document head SHALL preserve the hidden-element utility style and `<style data-webcompy-css>` for referenced `webcompy.css` rules
- **AND** elements already present from server rendering SHALL NOT be duplicated

#### Scenario: [Contract] Server-rendered head and scoped sections

- **WHEN** a page is generated on the server with a non-empty title, meta entries, a dynamic style, a pre-paint script, and a link
- **THEN** the head section SHALL contain the title, meta, hidden-element style, dynamic style, pre-paint script, and link in that order
- **AND** the layered style section SHALL separately contain the component-default style and `<style data-webcompy-css>`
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

### Requirement: Scoped CSS style elements SHALL be children of HeadElement [REQ-HEAD-003]

- **Boundary**: `contract`

Per-`RenderContext` Critical CSS (`<style data-webcompy-css>`) SHALL be owned by head rendering in both environments. Missing rule IDs SHALL be inserted once without duplication, pre-rendered SSR `<style data-webcompy-css>` elements SHALL be adopted on hydration, and server-rendered layered output SHALL start with the component-default style.

#### Scenario: [Contract] Registered component styles appear once

- **WHEN** components using `webcompy.css` render and the head updates repeatedly
- **THEN** each referenced rule ID SHALL appear once inside `<style data-webcompy-css>` without duplicating SSR elements or rules

### Requirement: HeadElement SHALL support testing via FakeBrowserDOMPort [REQ-HEAD-006]

- **Boundary**: `contract`

Live-client head rendering SHALL be verifiable without a real browser through `FakeBrowserDOMPort`. The fake port SHALL return its document-tree head node for the head selector and SHALL accept appended style children, making injected styles and repeat-render counts observable on that tree.

#### Scenario: [Contract] Fake-port rendering injects head styles

- **WHEN** a test renders a component using `webcompy.css`, installs the fake port, and renders the head
- **THEN** the fake head node SHALL contain the hidden-element style with text `*[hidden]{display: none;}`
- **AND** it SHALL contain `<style data-webcompy-css>` holding the collected `webcompy.css` rule

#### Scenario: [Contract] Fake-port rendering is idempotent

- **WHEN** head rendering runs a second time with unchanged state
- **THEN** the fake head node style child count SHALL be unchanged
- **AND** no duplicate style element SHALL be added
