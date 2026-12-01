# Spec Delta

## ADDED Requirements

### Requirement: Resource detection shall exclude virtual environment directories

Application resource auto-detection SHALL always exclude `.venv` and `venv` directory components alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*` directories so files inside local virtual environments nested within `app_package_path` are never included in `resource_allow_list` or materialized into `_webcompy-resource/`.

#### Scenario: Files inside .venv and venv are omitted from detected resources
- **WHEN** `app_package_path` contains `.venv/lib/site.html` or `venv/share/doc.txt` matching default resource patterns
- **THEN** neither file SHALL appear in the resolved `resource_allow_list`
- **AND** neither file SHALL be copied into build outputs under `_webcompy-resource/`

### Requirement: Static files and materialized build outputs shall be enumerated in deterministic sorted order

Static file discovery, build artifact resolution (`app_package_files`), and output materialization (`copy_static_files()` and `materialize_build_assets()`) SHALL enumerate files, wheels, and allow-listed resources in lexicographically sorted POSIX path/filename order so `BuildArtifacts`, `prebuild.json` (`static_files`, `resource_allow_list`), and generated `dist/` / `public/` outputs do not depend on filesystem or hash-set iteration order.

#### Scenario: Static files and build artifacts are ordered deterministically regardless of filesystem iteration order
- **WHEN** `static_files_dir`, allow-listed application resources, and generated wheels are enumerated during build artifact resolution or static output materialization
- **THEN** returned relative static file paths and collected `app_package_files` keys SHALL be in sorted lexicographical order
- **AND** `PrebuildManifest.static_files` SHALL match that deterministic sorted order across builds
