# prebuild-testing Specification

## Purpose

Verification specification for `prebuild`: each requirement traces exactly one `REQ-PREBUILD-*` requirement to deterministic tier-1 pass criteria based on manifest field equality and recorded file presence, with no wall-clock thresholds and no performance measurement; manifest-only validation is verified by outcomes that depend solely on manifest fields and recorded presence, never on file contents.

## Requirements

### Requirement: Atomic prebuild directory materialization verification [TEST-PREBUILD-001]

- **Traces**: `REQ-PREBUILD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; gitignore, v3 manifest, hashed UI/static CSS output, dangerous target rejection, failed-run preservation
- **Pass-Criteria**: SHALL hold: `.gitignore` equals `"*\n"`, `prebuild.json` has `schema_version==3`, recorded hashed CSS and non-CSS `public/` entries exist (no unhashed CSS), dangerous targets raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fixture app is prebuilt successfully, to each dangerous target, and with a forced failure
- **THEN** manifest fields, file lists, bytes, and raised exception types SHALL equal expected values
- **AND** A failed run leaves a pre-existing directory equal in file list and bytes.

### Requirement: Prerender depth and SSR gating verification [TEST-PREBUILD-002]

- **Traces**: `REQ-PREBUILD-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; none static all manifest and emitted route rows, history and hash mode gating, unenumerated and excluded route outcomes, component error no fallback HTML, PWA precache route parity
- **Pass-Criteria**: SHALL hold: manifest `prerendered_routes` keys, `has_404_html`, and `ssr_enabled` equal the expected values for `"none"`, `"static"`, and `"all"` (history and hash modes).

#### Scenario: Traced requirement 002 holds

- **WHEN** controlled route sets are built at each prerender depth, with an unenumerated dynamic route, an excluded route, a raising component, and PWA enabled
- **THEN** manifest field values, emitted file lists, precache entries, and raised exception types SHALL equal the expected values exactly
- **AND** Unenumerated or excluded routes raise or stay dynamic as specified, a component error emits no fallback HTML, and PWA precache entries equal the emitted routes.

### Requirement: Prebuilt ASGI serving verification [TEST-PREBUILD-003]

- **Traces**: `REQ-PREBUILD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; plugins, prerendered vs SSR, immutable hashed CSS headers, unhashed CSS `404`, resource headers, Emscripten inline bytes, missing env error
- **Pass-Criteria**: SHALL hold: plugins run across all modes; hashed UI/static CSS return `public, max-age=31536000, immutable` and unhashed CSS return `404`.

#### Scenario: Traced requirement 003 holds

- **WHEN** in-process requests cover each serving mode, hashed/unhashed CSS paths, and a missing env var
- **THEN** statuses, bodies, headers, counts, and exceptions SHALL equal expected values
- **AND** Pre-rendered bodies match files, dynamic routes carry SSR headers, resource cache headers match constants, mounts/RPC respond while pages/assets return `404`, Emscripten returns inline bytes, and missing `WEBCOMPY_PREBUILT_DIR` raises.

### Requirement: Standalone Python manifest emission verification [TEST-PREBUILD-004]

- **Traces**: `REQ-PREBUILD-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; emitted PREBUILD field and export equality, inside-package emit pre-write rejection, oversize 256 KiB and 1 MiB warning boundaries, disabled resource embedding none value, SSR embedded byte equality
- **Pass-Criteria**: SHALL hold: emitted `PREBUILD` fields equal manifest fields with `__all__==["PREBUILD"]`, inside-package emit raises before writing, and oversize embeds warn at 256 KiB and 1 MiB.

#### Scenario: Traced requirement 004 holds

- **WHEN** a controlled app is emitted outside and inside the app package, with embedded, oversize, and disabled resources
- **THEN** field values, warnings, file existence, and resource bytes SHALL equal the expected values exactly
- **AND** `--no-embed-resources` yields `embedded_resources is None`, and SSR reads equal embedded bytes.

### Requirement: Worker script persistence and serving verification [TEST-PREBUILD-005]

- **Traces**: `REQ-PREBUILD-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; absent field parse empty and omit serialization, traversal and non-py filename rejection, materialized file existence and manifest parity, presence-only validation ignoring content edits and removal failure, served byte and content-type equality
- **Pass-Criteria**: SHALL hold: absent `worker_scripts` parses empty and serializes omitted; traversal and non-`.py` values raise.

#### Scenario: Traced requirement 005 holds

- **WHEN** controlled manifests with absent, valid, and unsafe `worker_scripts` are parsed, built, edited, deprived of one file, and served
- **THEN** mappings, keys, validation outcomes, bodies, and content types SHALL equal the expected values exactly
- **AND** Worker files exist under `public/_webcompy-worker/`, `PREBUILD.worker_scripts` equals the manifest, validation checks presence only (content edits ignored, removal raises), and served bodies match file bytes as `text/x-python; charset=utf-8`.

### Requirement: Manifest v2 O(1) validation verification [TEST-PREBUILD-006]

- **Traces**: `REQ-PREBUILD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; v3 `ui_css_files`/`static_css_files`, schema/pyodide/base_url/missing-CSS rejection, version mismatch warning, read-only snapshot invariance
- **Pass-Criteria**: SHALL hold: loaded fields equal recorded v3 values; bad schema, `pyodide_version`, `base_url`, or missing recorded CSS raises; version mismatch warns only.

#### Scenario: Traced requirement 006 holds

- **WHEN** v3 manifests with mismatches, a missing archive, a missing hashed CSS file, and a loading template are loaded and served read-only
- **THEN** fields, warnings, outcomes, snapshots, and bytes SHALL equal expected values
- **AND** Validation checks only fields and presence, cold start preserves snapshots, and template/preload values match manifest values.

### Requirement: Per-worker dependency persistence and serving verification [TEST-PREBUILD-007]

- **Traces**: `REQ-PREBUILD-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; empty worker field omission at schema v2, recorded archive presence validation, archive byte serving under shared package prefix, main extra wheel and preload exclusion, unsafe filename rejection
- **Pass-Criteria**: SHALL hold: empty worker fields serialize and emit omitted at `schema_version==2`, and recorded archives validate from fields and presence only.

#### Scenario: Traced requirement 007 holds

- **WHEN** controlled manifests with empty, valid, and unsafe worker fields are serialized, emitted, validated, and served
- **THEN** keys, fields, outcomes, bodies, and preload lists SHALL equal the expected values exactly
- **AND** Served bodies equal archive bytes under `/_webcompy-app-package/`, archives stay out of `extra_wheel_filenames` and main preloads, and unsafe filenames raise.
