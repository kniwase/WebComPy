# Delta for docs-site-documents

## REMOVED Requirements

### Requirement: The Navbar dropdown state shall be read-only snapshot state driven by state-event composables [REQ-DOCSSITE-008]
**Reason**: Contradicted `v0.0.20` `docs_app/components/navigation.py`, which renders navbar menus using first-party `webcompy.ui.Dropdown` (`render_closed=True`, `align="end"`) and per-index boolean signals rather than `use_readonly_signal`, `use_document_event`, or `use_window_event`.
**Migration**: Replaced by `The Navbar dropdown menus shall use first-party Dropdown with exclusive open state [REQ-DOCSSITE-008]`.

## MODIFIED Requirements

### Requirement: A manifest shall be the single source of truth for the docs structure [REQ-DOCSSITE-001]

- **Boundary**: `api`

The docs app SHALL define an ordered section manifest and a documents index entry. Each page entry SHALL have label and path, MAY have group, and exactly one of Markdown source or component reference. Routes, sidebar, navbar dropdown, and Prev/Next order SHALL derive from it; the index SHALL NOT appear in navigation. Paths SHALL be unique and under the documents root.

#### Scenario: [API] Routes generated from manifest

- **WHEN** the router is constructed
- **THEN** documents children SHALL match manifest entries one-to-one (index first, then section pages in order), each lazy-loaded

#### Scenario: [API] Invalid entry rejected

- **WHEN** an entry sets both source and component, or neither
- **THEN** an error SHALL identify the offending entry at import or validation time

#### Scenario: [API] Path outside docs root rejected

- **WHEN** an entry path is neither the documents root nor under it
- **THEN** an error SHALL identify the offending entry at import or validation time

#### Scenario: [API] Manifest consistency test

- **WHEN** the manifest consistency test runs
- **THEN** every entry SHALL have a unique path, valid target, and existing Markdown file

### Requirement: The Home page shall present a landing layout with four bands [REQ-DOCSSITE-045]

- **Boundary**: `end-user`

Home SHALL consist of a hero with the `Build Frontend in Python` headline, a `PyScript` subtitle (`v0.0.20` `home.py` text), and `Get Started` plus repository links; a feature-cards band; a quick-start teaser with one `uv` command block, one first-component snippet, and an `Installation` link; and the shared site footer. Home SHALL NOT restate detailed installation steps owned by the documents installation page.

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

## ADDED Requirements

### Requirement: The Navbar dropdown menus shall use first-party Dropdown with exclusive open state [REQ-DOCSSITE-008]

- **Boundary**: `api`

`DocsNavbar` SHALL render manifest-grouped dropdowns using first-party `webcompy.ui.Dropdown` (`render_closed=True`, `align="end"`) backed by per-dropdown open signals so opening one menu closes all others and navigation link clicks close all open menus.

#### Scenario: [API] First-party Dropdown manages navbar menus exclusively

- **WHEN** `DocsNavbar` renders multiple dropdown entries and one opens or a menu link is clicked
- **THEN** `webcompy.ui.Dropdown` SHALL enforce exclusive open state and close all menus on navigation
