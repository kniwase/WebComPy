## MODIFIED Requirements

### Requirement: Scaffolded init project components shall use the standard HTML expression DSL and reactive_view [REQ-CLI-052]

- **Boundary**: `api`

`python -m webcompy init` SHALL generate starter application components authored exclusively with `webcompy.elements` lowercase tag factories, zero-argument or keyword-argument component calls, `RouterLink[...]` subscript children, and `with reactive_view:` blocks for reactive conditionals and list rendering, containing zero `webcompy.elements.raw` uppercase element calls.

#### Scenario: [API] Scaffolding a project produces standard DSL components that build and render

- **WHEN** a developer runs `python -m webcompy init` in an empty directory and renders the scaffolded application
- **THEN** every generated component module SHALL construct views via `webcompy.elements` (and `with reactive_view:` on dynamic views) with zero `webcompy.elements.raw` uppercase tag factory calls
- **AND** rendering the scaffolded home, input, and FizzBuzz routes SHALL succeed without errors
