# Spec Delta: pwa

## ADDED Requirements

### Requirement: PWA automatic precaching shall keep worker bootstraps precached while deferring heavy worker payloads
Under `precache="auto"`, `build_precache_entries()` SHALL retain lightweight `/_webcompy-worker/*.py` bootstrap scripts while excluding worker-only WASM wheels (`_webcompy-assets/packages/*` unused by main) and `worker_*_deps-*.zip` archives unless `precache_runtime=True`. When `precache_runtime=True`, those worker wheels and archives SHALL enter the precache manifest and its size warning.

#### Scenario: Deferring worker-only heavy payloads when precache_runtime is false
- **WHEN** PWA `precache="auto"` and `precache_runtime=False` are built for an app whose worker uses local `"numpy"` WASM wheel and `worker_chart_deps-0+sha.12345678.zip`
- **THEN** the generated precache manifest SHALL include `/_webcompy-worker/chart-*.py` and main `.zip`/`.whl` archives
- **THEN** it SHALL exclude `worker_chart_deps-0+sha.12345678.zip` and the worker-only `"numpy-*.whl"` under `/_webcompy-assets/packages/`
- **THEN** any WASM wheel also required by main `dependencies` SHALL remain handled identically to main WASM wheels

#### Scenario: Including worker payloads and warning cost when precache_runtime is true
- **WHEN** PWA `precache="auto"` and `precache_runtime=True` are enabled with local runtime/worker assets
- **THEN** worker-only WASM wheels and `worker_*_deps-*.zip` archives SHALL be included in the precache manifest and counted in the runtime storage size warning
