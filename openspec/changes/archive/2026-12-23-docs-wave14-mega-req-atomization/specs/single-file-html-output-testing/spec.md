# Delta for single-file-html-output-testing

## REMOVED Requirements

### Requirement: Single-file bundle emission verification [TEST-SINGLEHTML-001]
**Reason**: Refreshed alongside split of `REQ-SINGLEHTML-005` with concrete `Boundary-Classes`.
**Migration**: Split into `TEST-SINGLEHTML-001` and `TEST-SINGLEHTML-005`.

### Requirement: Inline decoding, file:// storage, and Blob Worker verification [TEST-SINGLEHTML-002]
**Reason**: Split into `TEST-SINGLEHTML-002`, `TEST-SINGLEHTML-006`, and `TEST-SINGLEHTML-007`.
**Migration**: Replaced by `TEST-SINGLEHTML-002`, `TEST-SINGLEHTML-006`, and `TEST-SINGLEHTML-007`.

## MODIFIED Requirements

### Requirement: Context-specific escaping verification [TEST-SINGLEHTML-003]

- **Traces**: `REQ-SINGLEHTML-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; JSON `</script><!--`, executable JS `</script>`/`</SCRIPT>`/`</regex/`, CSS `</style>`/`</STYLE>`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: JSON payload `</script><!--` becomes `<\/script>\u003c!--`; JS `</script>` and `</SCRIPT>` become `<\/script>` and `<\/SCRIPT>` while `</regex/` is unchanged; CSS `</style>` and `</STYLE>` become `<\/style>` and `<\/STYLE>`; generated HTML contains no unescaped `</script>` or `</style>` terminator inside those inlined blocks.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled JS, CSS, and JSON payloads containing `</script>`, `</SCRIPT>`, `</regex/`, `</style>`, `</STYLE>`, and `<!--` are emitted in single-file HTML
- **THEN** escaped substrings in the generated HTML SHALL equal the expected values exactly

### Requirement: Static and relative-resource warning verification [TEST-SINGLEHTML-004]

- **Traces**: `REQ-SINGLEHTML-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `static/` files present, relative `resources`, virtual `static_routes`, `prebuild` ignore warning, clean project with no warnings
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `static/` or relative-`resources` builds succeed, stderr contains `single_file=True`, `static/`, and `resources`, and files equal `["index.html"]`; `static_routes` stderr contains `skips virtual static_routes`; `prebuild` warns and ignores `single_file`; absent inputs mean stderr lacks `does not inline files under`.

#### Scenario: Traced requirement 004 holds

- **WHEN** controlled projects with `static/` files, relative-URL `resources`, virtual `static_routes`, `prebuild`, and clean inputs are processed with `single_file=True`
- **THEN** dist file lists and recorded stderr contents SHALL equal the expected values exactly

## ADDED Requirements

### Requirement: Single-file HTML bundle emission verification [TEST-SINGLEHTML-001]

- **Traces**: `REQ-SINGLEHTML-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `zip` + `whl` inline builds, worker `inline:` scripts/deps, missing app/worker archive bytes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: files equal `["index.html"]` with inline `pre-paint.js`/`main.js`/`inline_entry_code`, `<style data-webcompy-index-css>` without `@import url(`, CDN `index_url`, and exact `inline:<name>;base64,<payload>` bytes; missing bytes raise `WebComPyException`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture app is built with `--single-file` (with zip/whl and worker bytes) and rendered with missing archive/worker bytes
- **THEN** file lists, HTML markers, manifest fields, decoded bytes, and `WebComPyException` messages SHALL equal expected values exactly

### Requirement: Inline Base64 decoding verification [TEST-SINGLEHTML-002]

- **Traces**: `REQ-SINGLEHTML-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; Base64 `inline:` zip/whl archive decoding via `decodeInlineAsset`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: decoded `ArrayBuffer` bytes equal source archive bytes and relative `fetch` call count equals `0`.

#### Scenario: Traced requirement 002 holds

- **WHEN** the runtime asset loader decodes `inline:` archives
- **THEN** decoded bytes and `0` fetch calls SHALL hold with exact equality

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
