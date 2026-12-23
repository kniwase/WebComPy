# single-file-html-output-testing Specification

## Purpose

Verification specification for `single-file-html-output`: each requirement traces exactly one `REQ-SINGLEHTML-*` requirement to deterministic `tier-1` pass criteria based on generated HTML markers, `#wc-manifest` field equality, decoded bytes, stub fetch and storage outcomes, and recorded stderr, with no wall-clock thresholds. Mocked `window.origin === "null"` and stub worker factories verify `file://` and Blob behavior without a real browser load.

## Requirements

### Requirement: Single-file bundle emission verification [TEST-SINGLEHTML-001]

- **Traces**: `REQ-SINGLEHTML-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: files equal `["index.html"]`; inline `pre-paint.js`/`main.js`, `<style data-webcompy-index-css>` without `@import url(`, CDN `index_url`, and `inline:<name>;base64,<payload>` exact bytes, with `default_entry_url`, `<base>`, preloads, and `<script src=` absent; rejections raise `WebComPyException`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a controlled fixture app is generated with `--single-file`, generated with each rejected combination, and rendered with a missing archive byte entry
- **THEN** file lists, HTML markers, manifest fields, decoded bytes, and raised exception messages SHALL equal the expected values exactly

### Requirement: Inline decoding, file:// storage, and Blob Worker verification [TEST-SINGLEHTML-002]

- **Traces**: `REQ-SINGLEHTML-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: decoded bytes equal source bytes and relative `fetch` count equals `0`; mocked origin `"null"` gives `storage_unavailable=True`, default reads, in-memory-only writes, and an unchanged backend store; single-file spawn uses a `blob:` URL from inline entry code, standard spawn equals `default_entry_url` with Blob count `0`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a stubbed runtime decodes `inline:` archives, reads and writes storage under mocked `window.origin === "null"`, and spawns workers in single-file and standard modes
- **THEN** decoded bytes, fetch counts, storage values, backend store contents, spawn URLs, and Blob creation counts SHALL equal the expected values exactly

### Requirement: Context-specific escaping verification [TEST-SINGLEHTML-003]

- **Traces**: `REQ-SINGLEHTML-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: JSON payload `</script><!--` becomes `<\/script>\u003c!--`; JS `</script>` and `</SCRIPT>` become `<\/script>` and `<\/SCRIPT>` while `</regex/` is unchanged; CSS `</style>` and `</STYLE>` become `<\/style>` and `<\/STYLE>`; generated HTML contains no unescaped `</script>` or `</style>` terminator inside those inlined blocks.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled JS, CSS, and JSON payloads containing `</script>`, `</SCRIPT>`, `</regex/`, `</style>`, `</STYLE>`, and `<!--` are emitted in single-file HTML
- **THEN** escaped substrings in the generated HTML SHALL equal the expected values exactly

### Requirement: Static and relative-resource warning verification [TEST-SINGLEHTML-004]

- **Traces**: `REQ-SINGLEHTML-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `static/` or relative-`resources` builds succeed, stderr contains `single_file=True`, `static/`, and `resources`, and files equal `["index.html"]`; `static_routes` stderr contains `skips virtual static_routes`; absent inputs mean stderr lacks `does not inline files under`.

#### Scenario: Traced requirement 004 holds

- **WHEN** controlled projects with `static/` files, relative-URL `resources`, virtual `static_routes`, and none of those inputs are generated with `--single-file`
- **THEN** dist file lists and recorded stderr contents SHALL equal the expected values exactly
