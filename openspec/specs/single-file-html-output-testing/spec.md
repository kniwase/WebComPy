# single-file-html-output-testing Specification

## Purpose

Verification specification for `single-file-html-output`: each requirement traces exactly one `REQ-SINGLEHTML-*` requirement to deterministic `tier-1` pass criteria based on generated HTML markers, `#wc-manifest` field equality, decoded bytes, stub fetch and storage outcomes, and recorded stderr, with no wall-clock thresholds. Mocked `window.origin === "null"` and stub worker factories verify `file://` and Blob behavior without a real browser load.

## Requirements

### Requirement: Single-file HTML bundle emission verification [TEST-SINGLEHTML-001]

- **Traces**: `REQ-SINGLEHTML-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; inline `zip`+`whl`, worker `inline:` bytes, bundled `index.css` and optional `prose.css`, missing bytes error
- **Pass-Criteria**: SHALL hold: emits `["index.html"]` with inline JS, `<style data-webcompy-index-css>` (no `@import url(`), `<style data-webcompy-prose-css>` iff `use_prose_style=True`, ordered `<style data-webcompy-css>`, CDN `index_url`; missing bytes raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture app builds with `--single-file` under `use_prose_style=True`/`False` and renders with missing archive/worker bytes
- **THEN** file lists, HTML markers, manifest fields, decoded bytes, and `WebComPyException` messages SHALL equal expected values exactly

### Requirement: Inline Base64 decoding verification [TEST-SINGLEHTML-002]

- **Traces**: `REQ-SINGLEHTML-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; Base64 `inline:` zip/whl archive decoding via `decodeInlineAsset`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: decoded `ArrayBuffer` bytes equal source archive bytes and relative `fetch` call count equals `0`.

#### Scenario: Traced requirement 002 holds

- **WHEN** the runtime asset loader decodes `inline:` archives
- **THEN** decoded bytes and `0` fetch calls SHALL hold with exact equality

### Requirement: Context-specific escaping verification [TEST-SINGLEHTML-003]

- **Traces**: `REQ-SINGLEHTML-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; JSON `</script><!--`, executable JS `</script>`/`</SCRIPT>`/`</regex/`, CSS `</style>`/`</STYLE>`
- **Pass-Criteria**: SHALL hold: JSON payload `</script><!--` becomes `<\/script>\u003c!--`; JS `</script>` and `</SCRIPT>` become `<\/script>` and `<\/SCRIPT>` while `</regex/` is unchanged; CSS `</style>` and `</STYLE>` become `<\/style>` and `<\/STYLE>`.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled JS, CSS, and JSON payloads containing `</script>`, `</SCRIPT>`, `</regex/`, `</style>`, `</STYLE>`, and `<!--` are emitted in single-file HTML
- **THEN** escaped substrings in the generated HTML SHALL equal the expected values exactly
- **AND** Generated HTML contains no unescaped `</script>` or `</style>` terminator inside those inlined blocks.

### Requirement: Static and relative-resource warning verification [TEST-SINGLEHTML-004]

- **Traces**: `REQ-SINGLEHTML-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `static/` files present, relative `resources`, virtual `static_routes`, `prebuild` ignore warning, clean project with no warnings
- **Pass-Criteria**: SHALL hold: `static/` or relative-`resources` builds succeed, stderr contains `single_file=True`, `static/`, and `resources`, and files equal `["index.html"]`; `static_routes` stderr contains `skips virtual static_routes`.

#### Scenario: Traced requirement 004 holds

- **WHEN** controlled projects with `static/` files, relative-URL `resources`, virtual `static_routes`, `prebuild`, and clean inputs are processed with `single_file=True`
- **THEN** dist file lists and recorded stderr contents SHALL equal the expected values exactly
- **AND** `prebuild` warns and ignores `single_file`; absent inputs mean stderr lacks `does not inline files under`.

### Requirement: Single-file option validation verification [TEST-SINGLEHTML-005]

- **Traces**: `REQ-SINGLEHTML-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default `False`, non-bool, `standalone=True`, local `wasm_serving`/`runtime_serving`, `pwa.enabled=True`, `history` router, `mode="dev"`, `prebuilt_dir`, routerless/hash acceptance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid `hash`/routerless configs succeed and each rejected combination raises `WebComPyException` naming the rejected option.

#### Scenario: Traced requirement 005 holds

- **WHEN** `WebComPyBuildConfig` and `create_asgi_app` are invoked with valid and rejected `single_file` combinations
- **THEN** accepted configs and `WebComPyException` messages SHALL hold with exact equality

### Requirement: file:// origin StoragePort fallback verification [TEST-SINGLEHTML-006]

- **Traces**: `REQ-SINGLEHTML-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `window.origin === "null"` / `storage_unavailable=True` reads and writes for local and session storage
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `storage_unavailable=True` returns fallback defaults on read, keeps writes in memory only, and leaves persisted store/set calls empty.

#### Scenario: Traced requirement 006 holds

- **WHEN** `use_local_storage` and `use_session_storage` read and write under `storage_unavailable=True`
- **THEN** fallback values, in-memory updates, and untouched backend storage SHALL hold with exact equality

### Requirement: Scoped Blob Worker verification [TEST-SINGLEHTML-007]

- **Traces**: `REQ-SINGLEHTML-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `inline_entry_code` without `default_entry_url` vs standard `default_entry_url`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single-file spawn uses a `blob:` URL from `inline_entry_code` and revokes on terminate, while standard spawn uses `default_entry_url` with Blob count `0`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `WorkerHost` spawns workers under single-file and standard manifests
- **THEN** spawn URLs, revocation, and Blob counts SHALL hold with exact equality

### Requirement: Single-script single-file HTML output path and safety verification [TEST-SINGLEHTML-008]

- **Traces**: `REQ-SINGLEHTML-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; project `<dist>/index.html`, script default `./<stem>.html`, `--out`, `--dist`, PEP 723 precedence, sibling safety
- **Pass-Criteria**: SHALL hold: project mode emits `<dist>/index.html`, script default emits only `./<stem>.html`, `--out` keeps siblings, `--dist` emits `./public/index.html`, and HTML inlines runtime with no `<script src=`.

#### Scenario: Traced requirement 008 holds

- **WHEN** single-file generation runs for project mode and single-script default, `--out`, `--dist`, and `[tool.webcompy]` configurations
- **THEN** emitted file paths, intact sibling contents, and inline HTML markers SHALL match the stated values exactly
