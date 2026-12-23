# Delta for project-config

## REMOVED Requirements

### Requirement: WebComPyBuildConfig shall derive app and app_package_path from app_module [REQ-PROJCFG-005]
**Reason**: Exact duplicate of `REQ-CONFIG-001` and `REQ-CONFIG-004` (`app-config/spec.md`), which own `WebComPyBuildConfig(app_module, app_var=...)` module and package-path derivation.
**Migration**: Canonical specification is `REQ-CONFIG-001` and `REQ-CONFIG-004` in `openspec/specs/app-config/spec.md`.
