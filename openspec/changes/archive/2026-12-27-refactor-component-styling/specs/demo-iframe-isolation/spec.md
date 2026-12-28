## MODIFIED Requirements

### Requirement: Demo apps SHALL honor design tokens and fix cross-component scoped styling boundaries [REQ-DEMOISO-010]

- **Boundary**: `end-user`

Demo apps SHALL take surface, text, border, and accent colors from theme variables or explicit tokens meeting 4.5:1 contrast. Component styles authored with `webcompy.css` SHALL target their owning elements via hashed classes so child routes, slots, and lists receive them reliably.

#### Scenario: [EndUser] Interactive demos stay legible in both themes

- **WHEN** interactive demos render inside an iframe under light mode and dark mode across OS preferences
- **THEN** readable text, badges, buttons, inputs, modals, and dropdowns SHALL maintain at least 4.5:1 foreground-to-background contrast

#### Scenario: [EndUser] Child routes and slots carry owning styles

- **WHEN** `routing` child views, `migration_users` slotted cards, and tutorial task lists render
- **THEN** the rendered elements SHALL carry styles from their owning `webcompy.css` stylesheet or the shared demo stylesheet
