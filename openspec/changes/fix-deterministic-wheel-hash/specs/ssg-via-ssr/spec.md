# Spec Delta

## MODIFIED Requirements

### Requirement: generate_app_version() shall produce deterministic output when no explicit version is configured

When `generate_app_version()` is called without an explicit version string, it SHALL return a deterministic, stable value (`"0.0.0"`). It SHALL NOT use wall-clock time, random values, or other non-deterministic sources. `generate_app_version()` provides deterministic build version metadata for build manifests, PWA outputs, and explicit-version wheels; content-hashed browser wheels derive `0+sha.{hash8}` directly in a single pass from canonical package contents without depending on this intermediate version.

#### Scenario: Calling generate_app_version() twice with no explicit version
- **WHEN** `generate_app_version()` is called twice with `app_version=None`
- **THEN** both calls SHALL return the same value

#### Scenario: Calling generate_app_version() with an explicit version
- **WHEN** `generate_app_version(app_version="1.2.3")` is called
- **THEN** it SHALL return `"1.2.3"` unchanged
