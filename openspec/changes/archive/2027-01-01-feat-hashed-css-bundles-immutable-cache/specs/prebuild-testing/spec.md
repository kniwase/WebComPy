## MODIFIED Requirements

### Requirement: Atomic prebuild directory materialization verification [TEST-PREBUILD-001]

- **Traces**: `REQ-PREBUILD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; gitignore, v3 manifest, hashed UI/static CSS output, dangerous target rejection, failed-run preservation
- **Pass-Criteria**: SHALL hold: `.gitignore` equals `"*\n"`, `prebuild.json` has `schema_version==3`, recorded hashed CSS and non-CSS `public/` entries exist (no unhashed CSS), dangerous targets raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture app is prebuilt successfully, to each dangerous target, and with a forced failure
- **THEN** manifest fields, file lists, bytes, and raised exception types SHALL equal expected values
- **AND** A failed run leaves a pre-existing directory equal in file list and bytes.

### Requirement: Prebuilt ASGI serving verification [TEST-PREBUILD-003]

- **Traces**: `REQ-PREBUILD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; plugins, prerendered vs SSR, immutable hashed CSS headers, unhashed CSS `404`, resource headers, Emscripten inline bytes, missing env error
- **Pass-Criteria**: SHALL hold: plugins run across all modes; hashed UI/static CSS return `public, max-age=31536000, immutable` and unhashed CSS return `404`.

#### Scenario: Traced requirement 003 holds

- **WHEN** in-process requests cover each serving mode, hashed/unhashed CSS paths, and a missing env var
- **THEN** statuses, bodies, headers, counts, and exceptions SHALL equal expected values
- **AND** Pre-rendered bodies match files, dynamic routes carry SSR headers, resource cache headers match constants, mounts/RPC respond while pages/assets return `404`, Emscripten returns inline bytes, and missing `WEBCOMPY_PREBUILT_DIR` raises.

### Requirement: Manifest v2 O(1) validation verification [TEST-PREBUILD-006]

- **Traces**: `REQ-PREBUILD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; v3 `ui_css_files`/`static_css_files`, schema/pyodide/base_url/missing-CSS rejection, version mismatch warning, read-only snapshot invariance
- **Pass-Criteria**: SHALL hold: loaded fields equal recorded v3 values; bad schema, `pyodide_version`, `base_url`, or missing recorded CSS raises; version mismatch warns only.

#### Scenario: Traced requirement 006 holds

- **WHEN** v3 manifests with mismatches, a missing archive, a missing hashed CSS file, and a loading template are loaded and served read-only
- **THEN** fields, warnings, outcomes, snapshots, and bytes SHALL equal expected values
- **AND** Validation checks only fields and presence, cold start preserves snapshots, and template/preload values match manifest values.
