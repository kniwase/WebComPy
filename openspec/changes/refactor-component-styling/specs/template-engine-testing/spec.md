## MODIFIED Requirements

### Requirement: Content-bearing raw tags shall be rejected verification [TEST-TMPL-005]

- **Traces**: `REQ-TMPL-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; `<script>` rejection recommending `webcompy.css`/`raw_html`, `<style>`/`<iframe>`/`<noembed>`/`<noframes>`/`<xmp>` rejections
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each listed tag raises WebComPyException and the script message names both alternatives. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 005 holds

- **WHEN** each listed raw tag and a script tag are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

## REMOVED Requirements

### Requirement: CSS text shall parse into selector-keyed style dictionaries verification [TEST-TMPL-030]
**Reason**: Retired with `REQ-TMPL-030`.
**Migration**: Covered by `TEST-CSSSTYLE-002` and `TEST-CSSSTYLE-003`.

### Requirement: CSS text templates shall resolve holes before parsing verification [TEST-TMPL-031]
**Reason**: Retired with `REQ-TMPL-031`.
**Migration**: Covered by `TEST-CSSSTYLE-008`.

### Requirement: CSS text helpers shall be importable from the template package verification [TEST-TMPL-032]
**Reason**: Retired with `REQ-TMPL-032`.
**Migration**: Import from `webcompy.css`.

### Requirement: Scoped CSS limitations shall be observable in parsed output verification [TEST-TMPL-058]
**Reason**: Retired with `REQ-TMPL-058`.
**Migration**: Covered by `TEST-CSSSTYLE-003`, `TEST-CSSSTYLE-004`, and `TEST-CSSSTYLE-005`.
