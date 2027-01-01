## MODIFIED Requirements

### Requirement: layout.css SHALL ship in the layout layer alongside prose.css in the six-layer cascade [REQ-UILAYOUT-001]

- **Boundary**: `contract`

The bundled UI stylesheet (`/_webcompy-ui/index.<hash>.css`) SHALL inline `layout.css` inside `@layer layout` under the six-layer cascade (`reset, tokens, layout, components, prose, app`) in serving, SSG, and `single_file=True` HTML builds without emitting a separate `/_webcompy-ui/layout.css` file. `prose.<hash>.css` SHALL ship as a separate hashed bundle under `/_webcompy-ui/`, enabled by default via `WebComPyAppConfig.use_prose_style=True` and omitted when `False`.

#### Scenario: [Contract] Bundled stylesheet declares layout layer rules across serving, SSG, and single-file builds

- **WHEN** the UI stylesheet bundle is served, materialized by SSG, or inlined into a single-file HTML build with default and opted-out `use_prose_style`
- **THEN** `index.<hash>.css` SHALL inline `@layer layout` rules after `@layer tokens` and before `@layer components` with no `@import url(`, no standalone `/_webcompy-ui/layout.css` SHALL be served or emitted, and `prose.<hash>.css` SHALL remain separate (linked or inlined when `use_prose_style=True`, omitted when `False`)
