## MODIFIED Requirements

### Requirement: The docs section shall load the prose typography preset [REQ-DOCSSITE-009]

- **Boundary**: `end-user`

The docs app SHALL enable the prose stylesheet declaratively via `WebComPyAppConfig.use_prose_style` (default `True`) rather than hardcoding an unhashed stylesheet link. Only Markdown content opted in through the prose wrapper class SHALL receive prose styling; other pages SHALL be unaffected.

#### Scenario: [EndUser] Stylesheet present in head

- **WHEN** any docs page HTML is inspected
- **THEN** a stylesheet link to `/_webcompy-ui/prose.<hash>.css` SHALL be present

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets [REQ-DOCSSITE-030]

- **Boundary**: `contract`

Static hosting SHALL declare immutable one-year cache headers for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, `/_webcompy-worker/*`, `/_webcompy-runtime/*`, `/_webcompy-ui/*`, and `/_webcompy-static/*`, with no unhashed `/_webcompy-ui/index.css` override or `stale-while-revalidate` rule. Revalidation SHALL stay in force for `/_demos/*`, and `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`.

#### Scenario: [Contract] Generated output carries immutable cache rules

- **WHEN** static generation runs for the docs app
- **THEN** the generated headers file SHALL configure `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, `/_webcompy-worker/*`, `/_webcompy-runtime/*`, `/_webcompy-ui/*`, and `/_webcompy-static/*`
- **AND** no `/_webcompy-ui/index.css` override or `stale-while-revalidate` directive SHALL appear
- **AND** `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`
