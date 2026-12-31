## MODIFIED Requirements

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets [REQ-DOCSSITE-030]

- **Boundary**: `contract`

Static hosting SHALL declare immutable one-year cache headers for versioned runtime assets, application packages, resource fetches, and worker bootstrap scripts. Revalidation SHALL stay in force for HTML pages, LLM text files, mirrored Markdown endpoints, and unhashed static files, and `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`.

#### Scenario: [Contract] Generated output carries immutable cache rules

- **WHEN** static generation runs for the docs app
- **THEN** the generated headers file SHALL configure immutable one-year caching for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*`
- **AND** `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`
