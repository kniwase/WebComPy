# Spec Delta

## ADDED Requirements

### Requirement: Prebuild pipeline SHALL persist, validate, and serve generated worker scripts

`PrebuildManifest` (`schema_version = 1`) SHALL add optional `worker_scripts: Mapping[str, str]` (omitted from `to_dict()` when empty and rejecting invalid paths). `prebuild_app()` SHALL materialize `public/_webcompy-worker/` and emit `worker_scripts` in `--emit-python`. `validate_prebuild_manifest()` SHALL check script presence in O(1), and `create_prebuilt_asgi_app()` SHALL serve scripts via `_file_response()` and forward `worker_scripts` to `generate_html()`.

#### Scenario: Backward-compatible PrebuildManifest serialization for worker_scripts

- **WHEN** `PrebuildManifest.from_dict()` parses a legacy `schema_version == 1` manifest without a `"worker_scripts"` key
- **THEN** `manifest.worker_scripts` SHALL default to an empty immutable mapping and `manifest.to_dict()` SHALL omit `"worker_scripts"`
- **WHEN** `"worker_scripts"` contains a path traversal segment or non-`.py` filename
- **THEN** `PrebuildManifest.from_dict()` SHALL raise `WebComPyException`

#### Scenario: Prebuild materialization, O(1) validation, and --emit-python parity

- **WHEN** `prebuild_app(..., emit_python_path=...)` builds an app with generated workers
- **THEN** `<prebuilt_dir>/public/_webcompy-worker/{filename}` SHALL exist and `PREBUILD.worker_scripts` SHALL be emitted into the standalone Python manifest
- **AND** `validate_prebuild_manifest(..., serve_assets=True)` SHALL raise `WebComPyException` if any expected script under `public/_webcompy-worker/` is missing

#### Scenario: Threadless prebuilt serving serves worker scripts and injects HTML metadata

- **WHEN** `create_prebuilt_asgi_app()` serves a prebuilt app with `worker_scripts`
- **THEN** `GET {base_url}_webcompy-worker/{filename}` SHALL return `text/x-python; charset=utf-8` via `_file_response()` without spawning OS threads
- **AND** prebuilt SSR responses SHALL forward `worker_scripts` to `generate_html()`
