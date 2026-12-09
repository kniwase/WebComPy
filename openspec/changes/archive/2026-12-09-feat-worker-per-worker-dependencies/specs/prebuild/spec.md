# Spec Delta: prebuild

## ADDED Requirements

### Requirement: Prebuild pipeline shall persist, validate, and serve per-worker dependencies cleanly
`PrebuildManifest` (`schema_version = 1`) SHALL add optional `worker_packages` (`Mapping[str, Sequence[str]]`) and `worker_dep_archives` (`Mapping[str, str]`, archive filename only), omitted from `to_dict()` when empty. Manifest validation SHALL verify safe filenames and O(1) archive existence, admit `worker_dep_archives` to prebuilt `allowed_wheels` without entering `extra_wheel_filenames` or main preloads, emit them in `--emit-python`, and pass worker configs to `generate_html()`.

#### Scenario: Preserving schema_version 1 backwards compatibility when workers have no build dependencies
- **WHEN** an application has empty `worker_packages` and `worker_dep_archives`
- **THEN** `PrebuildManifest.to_dict()` and `--emit-python` SHALL omit both fields while keeping `schema_version = 1`

#### Scenario: Validating worker_dep_archives safety and isolating from main preloads
- **WHEN** `worker_dep_archives` contains `{"chart": "worker_chart_deps-0+sha.12345678.zip"}`
- **THEN** `validate_prebuild_manifest()` SHALL verify the filename contains no path separators or `..` and confirm `public/_webcompy-app-package/{filename}` exists in O(1)
- **THEN** `create_prebuilt_asgi_app()` SHALL allow serving that archive via `_webcompy-app-package/`, keep it out of `extra_wheel_filenames` and main `<link rel="preload">`, and pass worker package URLs (`{base_url}_webcompy-assets/packages/...` when `wasm_serving="local"`) and worker `lockFileURL` into `generate_html()`

#### Scenario: Rejecting unsafe worker_dep_archives filenames
- **WHEN** `PrebuildManifest.from_dict()` or `validate_prebuild_manifest()` inspects a `worker_dep_archives` entry containing `/`, `\`, `..`, or invalid characters
- **THEN** validation SHALL raise a manifest error rejecting the unsafe path
