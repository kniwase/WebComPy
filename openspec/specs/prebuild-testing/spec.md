# prebuild-testing Specification

## Purpose

Verification specification for `prebuild`: each requirement traces exactly one `REQ-PREBUILD-*` requirement to deterministic tier-1 pass criteria based on manifest field equality and recorded file presence, with no wall-clock thresholds and no performance measurement; manifest-only validation is verified by outcomes that depend solely on manifest fields and recorded presence, never on file contents.

## Requirements

### Requirement: Atomic prebuild directory materialization verification [TEST-PREBUILD-001]

- **Traces**: `REQ-PREBUILD-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; successful manifest gitignore and record presence, dangerous target pre-write rejection, failed run existing directory byte preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `.gitignore` content equals `"*\n"`, `prebuild.json` sits outside `public/` with `schema_version==2`, recorded `public/` entries exist, dangerous targets raise before any file change, and a failed run leaves a pre-existing directory equal in file list and bytes.

#### Scenario: Traced requirement 001 holds

- **WHEN** a controlled fixture app is prebuilt successfully, prebuilt to each dangerous target, and prebuilt again with a forced asset failure
- **THEN** manifest fields, file lists, bytes, and raised exception types SHALL equal the expected values exactly

### Requirement: Prerender depth and SSR gating verification [TEST-PREBUILD-002]

- **Traces**: `REQ-PREBUILD-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; none static all manifest and emitted route rows, history and hash mode gating, unenumerated and excluded route outcomes, component error no fallback HTML, PWA precache route parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: manifest `prerendered_routes` keys, `has_404_html`, and `ssr_enabled` equal the expected values for `"none"`, `"static"`, and `"all"` (history and hash modes), unenumerated or excluded routes raise or stay dynamic as specified, a component error emits no fallback HTML, and PWA precache entries equal the emitted routes.

#### Scenario: Traced requirement 002 holds

- **WHEN** controlled route sets are built at each prerender depth, with an unenumerated dynamic route, an excluded route, a raising component, and PWA enabled
- **THEN** manifest field values, emitted file lists, precache entries, and raised exception types SHALL equal the expected values exactly

### Requirement: Prebuilt ASGI serving verification [TEST-PREBUILD-003]

- **Traces**: `REQ-PREBUILD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; plugin execution across serving modes, prerendered versus dynamic SSR response rows, resource cache header constants and mounts RPC 404 isolation, Emscripten inline byte responses, missing environment directory construction error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_prebuilt_asgi_app(..., server_plugins=...)` runs plugins across all modes; pre-rendered bodies equal recorded files with zero rendering invocations, dynamic bodies carry SSR headers, resource cache headers equal the expected constants, mounts and `/_webcompy-rpc` respond while pages and assets return `404`, Emscripten responses are inline bytes, and a missing `WEBCOMPY_PREBUILT_DIR` raises.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled in-process requests cover each serving mode (with `server_plugins`), plus a missing-environment construction
- **THEN** statuses, bodies, headers, counts, and exceptions SHALL equal the expected values exactly

### Requirement: Standalone Python manifest emission verification [TEST-PREBUILD-004]

- **Traces**: `REQ-PREBUILD-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; emitted PREBUILD field and export equality, inside-package emit pre-write rejection, oversize 256 KiB and 1 MiB warning boundaries, disabled resource embedding none value, SSR embedded byte equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: emitted `PREBUILD` fields equal manifest fields with `__all__==["PREBUILD"]`, inside-package emit raises before writing, oversize embeds warn at 256 KiB and 1 MiB, `--no-embed-resources` yields `embedded_resources is None`, and SSR reads equal embedded bytes.

#### Scenario: Traced requirement 004 holds

- **WHEN** a controlled app is emitted outside and inside the app package, with embedded, oversize, and disabled resources
- **THEN** field values, warnings, file existence, and resource bytes SHALL equal the expected values exactly

### Requirement: Worker script persistence and serving verification [TEST-PREBUILD-005]

- **Traces**: `REQ-PREBUILD-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; absent field parse empty and omit serialization, traversal and non-py filename rejection, materialized file existence and manifest parity, presence-only validation ignoring content edits and removal failure, served byte and content-type equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: absent `worker_scripts` parses empty and serializes omitted, traversal and non-`.py` values raise, files exist under `public/_webcompy-worker/`, `PREBUILD.worker_scripts` equals the manifest, validation depends only on recorded presence (content edits ignored, removal raises), and served bodies equal file bytes as `text/x-python; charset=utf-8`.

#### Scenario: Traced requirement 005 holds

- **WHEN** controlled manifests with absent, valid, and unsafe `worker_scripts` are parsed, built, edited, deprived of one file, and served
- **THEN** mappings, keys, validation outcomes, bodies, and content types SHALL equal the expected values exactly

### Requirement: Manifest v2 O(1) validation verification [TEST-PREBUILD-006]

- **Traces**: `REQ-PREBUILD-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; v2 field equality and schema version constant, bad schema pyodide base_url rejection, version mismatch warning only, field and presence-only validation with cold-start snapshot invariance, template and preload value equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: loaded fields equal recorded values at `schema_version==2`, bad schema, `pyodide_version`, or `base_url` raises, version mismatch warns only, validation depends only on fields and presence, cold start leaves snapshots unchanged, and template and preload values equal manifest values.

#### Scenario: Traced requirement 006 holds

- **WHEN** controlled v2 manifests with mismatches, a missing archive, and a loading template are loaded and served read-only
- **THEN** fields, warnings, outcomes, snapshots, and bytes SHALL equal the expected values exactly

### Requirement: Per-worker dependency persistence and serving verification [TEST-PREBUILD-007]

- **Traces**: `REQ-PREBUILD-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; empty worker field omission at schema v2, recorded archive presence validation, archive byte serving under shared package prefix, main extra wheel and preload exclusion, unsafe filename rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: empty worker fields serialize and emit omitted at `schema_version==2`, recorded archives validate from fields and presence only, bodies equal archive bytes under `/_webcompy-app-package/`, archives stay out of `extra_wheel_filenames` and main preloads, and unsafe filenames raise.

#### Scenario: Traced requirement 007 holds

- **WHEN** controlled manifests with empty, valid, and unsafe worker fields are serialized, emitted, validated, and served
- **THEN** keys, fields, outcomes, bodies, and preload lists SHALL equal the expected values exactly
