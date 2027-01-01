## MODIFIED Requirements

### Requirement: The token file SHALL be served as a static asset in standalone mode [REQ-TOKENS-004]

- **Boundary**: `contract`

The framework SHALL inline the token stylesheet rules inside the bundled, content-hashed `/_webcompy-ui/index.<hash>.css` asset and link that file from the HTML `<head>`, without emitting a separate `/_webcompy-ui/tokens.css` file. This SHALL hold in standalone builds with zero external network requests.

#### Scenario: [Contract] Standalone build links tokens.css

- **WHEN** an application is generated with standalone mode enabled
- **THEN** `/_webcompy-ui/index.<hash>.css` SHALL exist containing `@layer tokens` rules, `/_webcompy-ui/tokens.css` SHALL NOT be emitted, the HTML SHALL link `{base_url}_webcompy-ui/index.<hash>.css`, and no external request SHALL fetch the tokens
