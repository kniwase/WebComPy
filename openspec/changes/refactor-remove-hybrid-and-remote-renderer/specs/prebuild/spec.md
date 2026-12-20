# Delta Specification: prebuild

## REMOVED Requirements

### Requirement: Prebuild pipeline shall persist, validate, and serve hybrid runtime_mode artifacts backward-compatibly
**Reason**: Hybrid `runtime_mode="micropython-worker"` artifacts (`mpy_wheel_filename`, `app_worker_script`, and `runtime_mode` manifest fields) are retired with the MicroPython renderer while existing `PREBUILD_SCHEMA_VERSION = 1` requirements remain active.
**Migration**: Omit hybrid fields from prebuild manifests and keep standard Pyodide prebuild assets.
