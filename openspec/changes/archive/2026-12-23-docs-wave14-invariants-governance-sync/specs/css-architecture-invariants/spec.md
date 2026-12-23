# Delta for css-architecture-invariants

## MODIFIED Requirements

### Requirement: Server output emits layer declaration before layered rules [INV-CSSARCH-007]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_html.py`

In server-generated HTML, every layered scoped style element SHALL appear after the framework base stylesheet declaring the fixed layer order—whether emitted as an external stylesheet link (including with a cache-busting version query) or as an inline `<style data-webcompy-index-css>` element in single-file builds. The declaration SHALL be the first occurrence of each layer name in document order.

#### Scenario: [Contract] Scoped styles follow the layer declaration link

- **WHEN** a server-generated page uses components with scoped styles
- **THEN** every scoped style element SHALL appear after the framework base stylesheet declaration in the head
- **AND** effective priority SHALL increase from reset through webcompy-scope

#### Scenario: [Contract] Full layer order holds without the prose stylesheet

- **WHEN** an application does not link the prose stylesheet
- **THEN** the layer declaration listing all five layers SHALL still precede all layered rules
- **AND** scoped styles SHALL retain the highest layered priority
