# Spec Delta

## ADDED Requirements

### Requirement: The framework shall declare GFM as the Markdown conformance target [REQ-MDCONF-001]

- **Boundary**: `contract`

`DefaultMarkdownParser` SHALL conform to GitHub Flavored Markdown: CommonMark plus GFM tables, task lists, strikethrough, autolinks, and disallowed raw HTML. The pinned cmark-gfm revision and SHA-256 hash SHALL be constants; the spec text SHALL NOT be committed and SHALL be downloaded, hash-verified, and cached on first use. Deviations SHALL be listed in the strict-xfail record.

#### Scenario: [Contract] Conformance target discoverable

- **WHEN** a developer inspects the conformance harness
- **THEN** the pinned cmark-gfm revision and SHA-256 hash SHALL be recorded as constants
- **AND** every currently deviating example SHALL have a strict-xfail record entry with a root-cause note

#### Scenario: [Contract] Baseline deviation counts recorded

- **WHEN** a developer inspects the strict-xfail record
- **THEN** the baseline SHALL record 654 passing, 18 xfailing, and 672 total examples
- **AND** passing plus xfailing SHALL equal total

#### Scenario: [Contract] Deviation list documented

- **WHEN** a developer inspects deviation records
- **THEN** each deviation SHALL be listed with its root cause as cmark-gfm emphasis divergence matching ecosystem implementations, a harness extension-application artifact, or an inherited block-layer or inline edge case
- **AND** deviations SHALL be tracked only via the strict-xfail record with no separate deviation marker

#### Scenario: [Contract] Template-syntax protection preserved

- **WHEN** code spans or code blocks contain `{{ }}` or `{% %}` text
- **THEN** rendered code content SHALL be literal with no interpolation or directive execution
- **AND** no context value SHALL appear inside code output

### Requirement: GFM spec examples shall run as a parametrized test suite [REQ-MDCONF-002]

- **Boundary**: `contract`

The harness SHALL obtain the pinned GFM spec text on demand, verify its SHA-256 hash, cache it in a local ignored directory, and parse it into exactly one parametrized case per numbered example, identified by example number and section. Each case SHALL compare parser HTML output with the expected HTML, ignoring only trailing whitespace.

#### Scenario: [Contract] Example extraction

- **WHEN** the conformance suite is collected
- **THEN** every numbered example in the cached spec text SHALL produce exactly one parametrized case identified by example number and section name

#### Scenario: [Contract] Offline execution after initial fetch

- **WHEN** the cached spec text already exists
- **THEN** all conformance cases SHALL execute without network access

#### Scenario: [Contract] Cache miss with network failure fails loudly

- **WHEN** the cached spec text is missing and download fails
- **THEN** the harness SHALL fail the run with an error instructing the user to populate the cache
- **AND** the harness SHALL NOT skip the cases

#### Scenario: [Contract] No parser-side special-casing

- **WHEN** parser output differs from expected HTML beyond trailing whitespace
- **THEN** the harness SHALL NOT compensate in the parser
- **AND** the example SHALL be recorded as not passing

### Requirement: Conformance failures shall be tracked as strict xfails [REQ-MDCONF-003]

- **Boundary**: `contract`

Every failing GFM example SHALL be listed by number in the checked-in strict-xfail record alongside the pinned revision, SHA-256 hash, baseline counts, and generation date, and SHALL run as a strict xfail. An example that starts passing while listed SHALL fail the suite until its entry is removed. A non-failing summary test SHALL report the current pass count.

#### Scenario: [Contract] Improvement flips a strict xfail

- **WHEN** a parser change makes a listed example pass
- **THEN** the strict xfail SHALL fail the suite
- **AND** the developer SHALL remove that example number from the strict-xfail record in the same change

#### Scenario: [Contract] Conformance rate visible

- **WHEN** the conformance suite completes
- **THEN** the passing and total counts SHALL be reported without failing the suite

#### Scenario: [Contract] Revision-pin mismatch rejected

- **WHEN** the pinned revision or SHA-256 hash is updated without regenerating the strict-xfail record
- **THEN** the suite SHALL fail with a mismatch error naming the stale record

### Requirement: HTML template parsing shall be environment-parity verified [REQ-MDCONF-004]

- **Boundary**: `contract`

Template parsing SHALL produce identical element trees on server (CPython) and browser (Pyodide) for `textarea`, `title`, `pre`, character-reference edge cases, and unclosed `plaintext`. `textarea` and `title` SHALL be parsed via explicit RCDATA mode independent of stdlib version. A parity scenario SHALL compare server and browser trees over the same templates.

#### Scenario: [Contract] Parity regression guard

- **WHEN** the parity scenario runs
- **THEN** the browser-produced tree for each version-sensitive template SHALL equal the server-produced tree exactly

#### Scenario: [Contract] RCDATA elements pinned explicitly

- **WHEN** `textarea` or `title` markup is rendered
- **THEN** its content SHALL be parsed as RCDATA text identically on server and browser

## REMOVED Requirements

### Requirement: The framework shall declare GFM as the Markdown conformance target
**Reason**: Superseded by the refreshed `REQ-MDCONF-001` requirement in this delta.
**Migration**: Use `REQ-MDCONF-001` in the `markdown-conformance` spec; GFM target, pinned revision/hash, and deviation recording are unchanged.

### Requirement: GFM spec examples shall run as a parametrized test suite
**Reason**: Superseded by the refreshed `REQ-MDCONF-002` requirement in this delta.
**Migration**: Use `REQ-MDCONF-002` in the `markdown-conformance` spec; on-demand fetch, hash verification, caching, and trailing-whitespace-only comparison are unchanged.

### Requirement: Conformance failures shall be tracked as strict xfails
**Reason**: Superseded by the refreshed `REQ-MDCONF-003` requirement in this delta.
**Migration**: Use `REQ-MDCONF-003` in the `markdown-conformance` spec; strict-xfail listing and summary reporting are unchanged.

### Requirement: Tests pinning GFM deviations shall be marked for retirement
**Reason**: Retired with no replacement requirement: the separate deviation marker is not used anywhere in the current test suite; deviations are tracked solely via the strict-xfail record (verified against the conformance harness and its recorded deviations).
**Migration**: Use `REQ-MDCONF-001` (deviation documentation) and `REQ-MDCONF-003` (strict-xfail tracking) in the `markdown-conformance` spec; no marker-based selection exists.

### Requirement: HTML template parsing shall be environment-parity verified
**Reason**: Superseded by the refreshed `REQ-MDCONF-004` requirement in this delta (renumbered after retirement of the obsolete deviation-marker requirement).
**Migration**: Use `REQ-MDCONF-004` in the `markdown-conformance` spec; server/browser tree parity and explicit RCDATA handling are unchanged.
