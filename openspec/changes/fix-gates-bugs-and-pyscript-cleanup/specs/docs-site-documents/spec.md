## MODIFIED Requirements

### Requirement: The Home page shall present a landing layout with four bands [REQ-DOCSSITE-045]

- **Boundary**: `end-user`

Home SHALL consist of a hero with the `Build Frontend in Python` headline, a `Pyodide` subtitle, and `Get Started` plus repository links; a feature-cards band; a quick-start teaser with one `uv` command block, one first-component snippet, and an `Installation` link; and the shared site footer. Home SHALL NOT restate detailed installation steps owned by the documents installation page.

#### Scenario: [EndUser] Hero headline and links

- **WHEN** the Home page renders
- **THEN** it SHALL show the headline, a Get Started link to `/documents/getting-started/what-is-webcompy`, and a repository link

#### Scenario: [EndUser] Feature cards align without orphan slots

- **WHEN** the feature-cards grid renders at desktop, tablet, and mobile widths
- **THEN** rows SHALL fill evenly with no lone orphan card and uniform grid-gap spacing

#### Scenario: [EndUser] No duplicated installation instructions

- **WHEN** the Home page content is inspected
- **THEN** no package-manager instructions block and no lockfile command table SHALL be present

#### Scenario: [EndUser] Footer band renders once

- **WHEN** the Home page renders
- **THEN** a single footer SHALL contain the source link, Discussions link, and a direct llms.txt link
