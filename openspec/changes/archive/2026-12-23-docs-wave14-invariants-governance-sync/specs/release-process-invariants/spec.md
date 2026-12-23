# Delta for release-process-invariants

## MODIFIED Requirements

### Requirement: Documentation variants without in-repo hosting config [INV-RELEASE-006]

- **Boundary**: `contract`
- **Scope**: `docs_app/app.py` (`WEBCOMPY_DOCS_VARIANT`), `docs_app/layout/__init__.py` (`DocsRoot`), `docs_app/_llms.py`

Documentation hosting SHALL use external platform Git integration with no in-repository hosting configuration or tokens. The development variant SHALL render a banner and noindex metadata; the release variant SHALL omit both and retain verification metadata. The canonical site URL SHALL remain the release origin.

#### Scenario: [Contract] Development variant renders banner and noindex

- **WHEN** documentation builds with the development variant environment variable
- **THEN** every page SHALL render the development banner after the skip link, linking to the release site, with a note role
- **AND** `<head>` SHALL contain noindex metadata and SHALL NOT contain verification metadata

#### Scenario: [Contract] Release variant omits development traces

- **WHEN** documentation builds without the development variant variable
- **THEN** no page SHALL contain banner markup or noindex metadata and verification metadata SHALL remain
