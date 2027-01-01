## MODIFIED Requirements

### Requirement: Demo iframes SHALL load framework design tokens and synchronize with parent theme changes [REQ-DEMOISO-009]

- **Boundary**: `end-user`

The demo shell template SHALL reference the framework stylesheet via `__WEBCOMPY_UI_INDEX_CSS__` (and `__WEBCOMPY_UI_PROSE_CSS__`) placeholders resolved to hashed `/_webcompy-ui/<name>.<hash>.css` URLs during build and serving, and mirror the parent theme from `style[data-webcompy-dynamic]` at startup and on parent style changes. Without a parent frame it SHALL fall back to the `webcompy-theme` cookie and OS preference.

#### Scenario: [EndUser] Live parent theme toggle updates the mounted demo

- **WHEN** a user toggles the site theme between light and dark on a page with an embedded demo iframe
- **THEN** the iframe dynamic style SHALL update to match the parent without reloading the iframe
- **AND** background, text, border, and form-control colors SHALL switch to the selected theme

#### Scenario: [EndUser] Standalone shell uses cookie fallback

- **WHEN** the shell is opened without a same-origin parent frame
- **THEN** it SHALL initialize with the resolved `/_webcompy-ui/index.<hash>.css` plus the `webcompy-theme` cookie or OS preference
- **AND** initialization SHALL complete without script errors
