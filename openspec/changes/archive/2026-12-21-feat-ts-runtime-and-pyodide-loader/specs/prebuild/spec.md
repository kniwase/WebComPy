# Delta Specification: prebuild

## ADDED Requirements

### Requirement: PrebuildManifest stores optional JS runtime file map under schema version 1
`PrebuildManifest` SHALL include an optional `js_runtime_files: Mapping[str, str]` field defaulting to an empty mapping wrapped in `MappingProxyType` (matching existing immutable `PrebuildManifest` mapping fields) while keeping `PREBUILD_SCHEMA_VERSION = 1` for backward compatibility until Change 3.

#### Scenario: Existing v1 manifest deserializes without js_runtime_files
- **WHEN** a v1 prebuild manifest JSON without `js_runtime_files` is loaded
- **THEN** `PrebuildManifest` loads cleanly with an empty immutable `MappingProxyType` for `js_runtime_files`
