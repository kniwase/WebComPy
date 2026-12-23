# markdown-conformance-testing Specification

## Purpose

Verification specification for Markdown GFM conformance: each requirement traces exactly one `REQ-MDCONF-*` requirement to deterministic tier-3 pass criteria asserting exact parser HTML output against GFM expected output, strict-xfail bookkeeping, and server/browser template-parsing parity, without wall-clock thresholds.

## Requirements

### Requirement: GFM conformance target verification [TEST-MDCONF-001]

- **Traces**: `REQ-MDCONF-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract` — every non-listed GFM example, deviating-example root-cause notes, code spans and blocks containing template syntax
- **Pass-Criteria**: Parser HTML output SHALL equal the expected GFM HTML exactly for every non-listed example (trailing-whitespace-insensitive), and code spans/blocks containing template syntax SHALL render literal text with no bound context values.

#### Scenario: Traced requirement 001 holds

- **WHEN** each non-listed GFM example renders and code content containing template syntax renders
- **THEN** HTML output SHALL equal expected GFM HTML exactly and code output SHALL be literal with no context values

### Requirement: Parametrized GFM suite verification [TEST-MDCONF-002]

- **Traces**: `REQ-MDCONF-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract` — collection, cached offline run, cache-miss failure, whitespace-only comparison
- **Pass-Criteria**: Collection SHALL yield exactly one case per numbered example (672 total); cached cases SHALL run with network disabled; missing cache with failed download SHALL raise a cache-population error without skipping; comparison SHALL ignore only trailing whitespace.

#### Scenario: Traced requirement 002 holds

- **WHEN** the suite collects with cache present, collects with cache missing and download failing, and compares outputs differing beyond trailing whitespace
- **THEN** exactly 672 cases SHALL exist, cached cases SHALL run offline, the cache miss SHALL fail loudly without skipping, and non-whitespace differences SHALL be recorded as not passing

### Requirement: Strict-xfail tracking verification [TEST-MDCONF-003]

- **Traces**: `REQ-MDCONF-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract` — listed-example strict xfail, unexpected-pass flip, record revision/hash and baseline integrity, summary reporting
- **Pass-Criteria**: Each listed example SHALL xfail strictly (unexpected pass fails the suite); record revision/SHA-256 SHALL equal pinned constants with baseline 654 + 18 = 672, unique in-range numbers, and notes on block-section entries; summary SHALL report passing/total without failing.

#### Scenario: Traced requirement 003 holds

- **WHEN** listed examples run, a listed example is made to pass, and the pinned revision/hash differ from the record
- **THEN** listed examples SHALL xfail strictly, the unexpected pass SHALL fail the suite, and the mismatch SHALL fail with an error naming the stale record

### Requirement: Environment-parity verification [TEST-MDCONF-004]

- **Traces**: `REQ-MDCONF-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: `contract` — `textarea`, `title`, `pre`, character-reference, unclosed `plaintext`, and adjacent-interpolation templates on server and browser
- **Pass-Criteria**: Browser-produced trees SHALL equal server-produced trees exactly for every parity template, and `textarea`/`title` content SHALL parse as RCDATA text identically in both environments.

#### Scenario: Traced requirement 004 holds

- **WHEN** the parity template set renders on server and in browser, including `textarea` and `title` markup
- **THEN** every browser-produced tree SHALL equal the server-produced tree exactly with RCDATA content parsed identically
