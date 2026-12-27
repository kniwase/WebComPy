## MODIFIED Requirements

### Requirement: Content-bearing raw tags shall be rejected [REQ-TMPL-005]

- **Boundary**: `api`

`<script>`, `<style>`, `<iframe>`, `<noembed>`, `<noframes>`, and `<xmp>` SHALL raise `WebComPyException`. The `<script>` message SHALL recommend `webcompy.css` and `raw_html` alternatives.

#### Scenario: [API] Script rejected with guidance

- **WHEN** the source contains `<script>alert(1)</script>`
- **THEN** `WebComPyException` SHALL be raised recommending `webcompy.css` or `raw_html`

#### Scenario: [API] Other listed tags rejected

- **WHEN** the source contains `<style>`, `<iframe>`, `<noembed>`, `<noframes>`, or `<xmp>`
- **THEN** `WebComPyException` SHALL be raised for each listed tag

## REMOVED Requirements

### Requirement: CSS text shall parse into selector-keyed style dictionaries [REQ-TMPL-030]
**Reason**: Abolished with `scoped_style` and replaced by `webcompy.css` (`StyleSheet`, `css.raw`).
**Migration**: Use `webcompy.css.StyleSheet` or `webcompy.css.css.raw`.

### Requirement: CSS text templates shall resolve holes before parsing [REQ-TMPL-031]
**Reason**: Abolished with `reactive_scoped_style` and replaced by reactive CSS custom properties (`REQ-CSSSTYLE-008`).
**Migration**: Use `StyleSheet` rules referencing `var(--custom-prop)` with `style={"--custom-prop": signal}`.

### Requirement: CSS text helpers shall be importable from the template package [REQ-TMPL-032]
**Reason**: `css_text` and `css_text_template` are removed from `webcompy.template`.
**Migration**: Import styling helpers from `webcompy.css`.

### Requirement: Scoped CSS limitations shall be observable in parsed output [REQ-TMPL-058]
**Reason**: Abolished with `css_text` and `css_text_template` scoped CSS parser removal.
**Migration**: Use `webcompy.css.GlobalStyleSheet`, `StyleSheet`, and `keyframes()`.
