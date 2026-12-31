# Docs LLMs Txt Specification

## Purpose

Defines the LLM-facing documentation suite published under https://webcompy.net/ — including /llms.txt, /llms-small.txt, /llms-full.txt, and URL-mirrored .md page endpoints — together with cross-surface discovery links and continuous freshness governance.

## Requirements

### Requirement: Docs site SHALL serve llmstxt.org-compliant index and context bundles [REQ-DOCSLLMS-001]

- **Boundary**: `contract`

The documentation application SHALL publish the index and both context bundles as UTF-8 plain text without a byte-order mark, served successfully without redirects. The index SHALL follow the standard hierarchy with one top-level title, a summary blockquote, a heading-free preamble, categorized link sections, and a final optional section.

#### Scenario: [Contract] Index structure is compliant

- **WHEN** a client requests the index endpoint
- **THEN** the response SHALL succeed without redirects and SHALL contain the title, summary, preamble, categorized links, and optional section in order

#### Scenario: [Contract] Compact bundle includes core categories

- **WHEN** a client requests the compact bundle
- **THEN** the preamble plus the Getting Started, Basic Usage, and Server and Tooling contents SHALL be included with index links for remaining categories

#### Scenario: [Contract] Full bundle includes every manifest page

- **WHEN** a client requests the full bundle
- **THEN** the preamble plus all manifest page contents with inlined demo sources SHALL be included

### Requirement: Preamble SHALL provide concepts, guardrails, minimal example, and essential API cheat sheet [REQ-DOCSLLMS-002]

- **Boundary**: `contract`

The authored preamble before the first section heading SHALL contain no Markdown headings outside code blocks and SHALL cover the dual-environment model with three-value environment detection, reactivity and Light DOM principles, peer worker RPC, anti-hallucination guardrails, a runnable minimal example, an essential API cheat sheet, and bundle pointers, staying within both byte budgets.

#### Scenario: [Contract] Preamble format and symbol checks pass

- **WHEN** the LLM documentation checker validates the preamble and bundles
- **THEN** no heading SHALL appear outside code blocks, every cheat-sheet symbol SHALL resolve on its declared module, and both budgets SHALL hold

### Requirement: Every manifest documentation page SHALL have a normalized mirrored Markdown endpoint [REQ-DOCSLLMS-003]

- **Boundary**: `contract`

Every manifest page SHALL be exposed at its mirrored Markdown URL with normalized body text: generator and author markers stripped, and demo sources appended as fenced code for demo-backed pages.

#### Scenario: [Contract] Standard and component pages mirror

- **WHEN** a client requests a mirrored page URL
- **THEN** the server SHALL return Markdown content type with normalized body text

#### Scenario: [Contract] Demo sources are inlined

- **WHEN** a client requests a demo-backed page mirror
- **THEN** the corresponding demo application source SHALL appear as a fenced Python block

#### Scenario: [Contract] API markers are stripped

- **WHEN** a client requests an API reference mirror
- **THEN** internal generator and author comment markers SHALL be absent from the body

### Requirement: Site UI, head metadata, and READMEs SHALL link to LLM documentation [REQ-DOCSLLMS-004]

- **Boundary**: `end-user`

The docs site SHALL advertise the LLM index in page head metadata, in the shared footer, and in a discovery card on the documents index. Both readme files SHALL link to the index and both bundles.

#### Scenario: [EndUser] Head and footer discovery present

- **WHEN** any docs page renders
- **THEN** the head SHALL contain the alternate Markdown link without a cache-busting query and the footer SHALL contain a direct index anchor

#### Scenario: [EndUser] Index card and readme links present

- **WHEN** the documents index or either readme is inspected
- **THEN** the discovery card SHALL link all bundles and mirrored endpoints and both readmes SHALL link all three bundle URLs

### Requirement: Python packages and CLI help SHALL surface llms.txt discovery references [REQ-DOCSLLMS-005]

- **Boundary**: `contract`

All four published packages SHALL reference the LLM index URL in top-level and primary entry-point docstrings and in package URL metadata, and the CLI help epilog SHALL display the bundle URLs. Docstring checks SHALL continue to pass with no specification-artifact references.

#### Scenario: [Contract] Docstring rules still pass everywhere

- **WHEN** docstring and structure checks run after the reference update
- **THEN** all checks SHALL pass and help on each package and entry point SHALL expose the index URL

#### Scenario: [Contract] Metadata and CLI help surface the URLs

- **WHEN** package metadata or CLI help output is inspected
- **THEN** documentation and LLM Docs URLs SHALL be present

### Requirement: Multi-layer CI and governance checks SHALL keep LLM docs synchronized [REQ-DOCSLLMS-006]

- **Boundary**: `contract`

A validation script SHALL run in CI and local CI verifying format, complete manifest coverage, demo resolution, per-module symbol membership, and byte budgets. Governance rules SHALL require keeping the preamble current when public APIs or docs change.

#### Scenario: [Contract] Drift gate catches stale documentation

- **WHEN** a page, demo source, symbol, format rule, or budget is violated
- **THEN** the checker SHALL report the violation and exit non-zero

#### Scenario: [Contract] Governance requires synchronous updates

- **WHEN** a change modifies public APIs or docs structure
- **THEN** task rules and review rules SHALL require preamble verification in the same change

### Requirement: LLM preamble and checker SHALL cover data package idioms and guardrails [REQ-DOCSLLMS-007]

- **Boundary**: `contract`

The preamble and checker SHALL include `webcompy.data` and `webcompy_server.data` in the architectural overview, guardrails, and cheat-sheet export verification, including the shared-worker pinning rule and external connection-config placement, within both byte budgets.

#### Scenario: [Contract] Data exports and demo sources verify

- **WHEN** the LLM documentation checker runs
- **THEN** every `webcompy.data` and `webcompy_server.data` cheat-sheet symbol SHALL resolve, the SQLite analytics demo sources SHALL inline, all manifest and demo-backed pages SHALL be included, and all checks SHALL pass

### Requirement: LLM documentation bundles shall include canonical HTML DSL and reactive_view patterns within size budgets [REQ-DOCSLLMS-008]

- **Boundary**: `api`

`llms.txt`, `llms-small.txt`, and `llms-full.txt` SHALL include canonical examples of `webcompy.elements` (`tag(**attrs)[children]`), `slot()`, zero-argument/keyword component calls, and `with reactive_view:` blocks imported from `webcompy.reactive_view` (including decoration-time grammar rules) while remaining within their enforced character budgets.

#### Scenario: [API] Validating LLM documentation after HTML DSL and reactive_view additions

- **WHEN** the LLM documentation validation check runs against the generated `llms*.txt` outputs
- **THEN** all three bundles SHALL contain `webcompy.elements` and `reactive_view` usage rules and pass every budget and link validation check

### Requirement: LLM documentation bundles SHALL cover webcompy.flow idioms and guardrails within byte budgets [REQ-DOCSLLMS-009]

- **Boundary**: `api`

The LLM preamble and generated `llms.txt` / `llms-small.txt` / `llms-full.txt` bundles SHALL document `@define_flow_component()`, `FlowUI` control flows, double-decorator routing, and the no-rerun signal model while staying within enforced byte budgets and passing the LLM docs sync check.

#### Scenario: [API] LLM docs checker validates webcompy.flow preamble coverage and size budgets

- **WHEN** the LLM documentation sync checker runs against the updated preamble and bundles
- **THEN** `webcompy.flow` idioms SHALL be present and all bundle size and sync checks SHALL pass
