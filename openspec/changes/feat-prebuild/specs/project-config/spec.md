# Spec Delta

## ADDED Requirements

### Requirement: WebComPyBuildConfig shall configure prebuild output directory and prerender depth

`WebComPyBuildConfig` SHALL provide `prebuild_dir: str = ".webcompy-build"` and `prerender: Literal["none", "static", "all"] = "none"`. Relative `prebuild_dir` paths SHALL resolve relative to `app_package_path` (matching `dist` and `static_files_dir`), while absolute paths SHALL be used as-is. `WebComPyBuildConfig.__post_init__` SHALL validate that `prerender` is one of `"none"`, `"static"`, or `"all"`, raising `WebComPyException` otherwise.

#### Scenario: Default prebuild configuration values
- **WHEN** `WebComPyBuildConfig(app_module)` is created without `prebuild_dir` or `prerender`
- **THEN** `config.prebuild_dir` SHALL equal `".webcompy-build"` and `config.prerender` SHALL equal `"none"`

#### Scenario: Invalid prerender value raises at config construction
- **WHEN** `WebComPyBuildConfig(app_module, prerender="invalid")` is constructed
- **THEN** `WebComPyException` SHALL be raised naming valid options `"none"`, `"static"`, and `"all"`
