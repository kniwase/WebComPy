# Spec Delta

## ADDED Requirements

### Requirement: Docs site SHALL expose llms.txt via shared footer, head alternate link, and /documents index

`DocsRoot` SHALL render a shared site `<footer>` (`Source Code`, `Discussions`, `<a href="/llms.txt">llms.txt</a>`) across Home and `/documents/*`, `docs_app/app.py` SHALL emit `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` without query-hash rewriting, and `/documents` SHALL display a `For LLMs & AI Coding Agents` card respecting sequential `H1 -> H2` heading hierarchy.

#### Scenario: Docs routes render shared footer and unhashed alternate head link

- **WHEN** any `/documents/*` page renders in SSR or SSG HTML
- **THEN** `<head>` SHALL include `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` without `?v=` query parameters
- **AND** the shared site `<footer>` SHALL remain visible with the `llms.txt` link

#### Scenario: /documents index displays LLM discovery card

- **WHEN** a user visits `/documents`
- **THEN** a "For LLMs & AI Coding Agents" card SHALL appear linking `/llms.txt`, `/llms-small.txt`, and `/llms-full.txt` and explaining the `<page-url>.md` convention without breaking `H1 -> H2` heading order

### Requirement: Docs app configuration SHALL wire LLM static routes and exclude preamble from resources

`docs_app/webcompy_config.py` SHALL register the LLM documentation routes via `static_routes` and configure `resource_exclude` to exclude `llms_preamble.md` (alongside `static/**` and `dist/**`) so authoring sources are not served under `/_webcompy-resource/`.

#### Scenario: Preamble excluded from resource allow-list

- **WHEN** `resolve_build_artifacts()` inspects `docs_app`
- **THEN** `llms_preamble.md` SHALL NOT appear in `resource_allow_list` or `dist/_webcompy-resource/`
