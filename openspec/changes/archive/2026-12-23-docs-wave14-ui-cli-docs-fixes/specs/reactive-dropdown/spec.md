# Delta for reactive-dropdown

## REMOVED Requirements

### Requirement: Dropdown state SHALL be managed by reactive Signals [REQ-RDROP-001]
**Reason**: Obsolete custom docs-navbar pattern (`aria-haspopup="true"`) with zero implementation or tests in `v0.0.20`; `docs_app/components/navigation.py` uses first-party `webcompy.ui.Dropdown`.
**Migration**: First-party `Dropdown` is specified in `openspec/specs/ui-overlay/spec.md`.

### Requirement: Dropdown menus SHALL close when clicking outside [REQ-RDROP-002]
**Reason**: Obsolete custom docs-navbar pattern with zero implementation in `v0.0.20`.
**Migration**: First-party `Dropdown` outside-click behavior is specified in `openspec/specs/ui-overlay/spec.md`.

### Requirement: Dropdown menus SHALL support multiple instances with exclusive display [REQ-RDROP-003]
**Reason**: Obsolete custom docs-navbar pattern with zero implementation in `v0.0.20`.
**Migration**: First-party `Dropdown` ownership and navbar wiring are covered by `ui-overlay/spec.md` and `docs-site-documents/spec.md`.

### Requirement: Dropdowns SHALL maintain proper ARIA attributes [REQ-RDROP-004]
**Reason**: Obsolete `aria-haspopup="true"` custom navbar pattern with zero implementation in `v0.0.20`.
**Migration**: First-party `Dropdown` ARIA (`aria-haspopup="menu"`, `role="menu"`) is specified in `openspec/specs/ui-overlay/spec.md`.

### Requirement: Navigation links SHALL remain functional [REQ-RDROP-005]
**Reason**: Obsolete custom docs-navbar pattern with zero implementation in `v0.0.20`.
**Migration**: Covered by `ui-overlay/spec.md` and `docs-site-documents/spec.md`.
