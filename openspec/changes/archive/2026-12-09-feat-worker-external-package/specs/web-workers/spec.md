# Spec Delta: web-workers

## ADDED Requirements

### Requirement: External worker package entrypoints shall run in isolation across deployment modes
An application registering a `WebWorker(name, entrypoint="<ext_pkg>.<mod>:<attr>")` backed by `WorkerBuildConfig(package_path=...)` SHALL execute the external worker entrypoint inside the browser `PyWorker` across live SSR, `generate` SSG, `prebuild`, and `standalone=True` non-root `base_url` deployments while keeping the main thread free of external worker code and packages.

#### Scenario: Executing external worker package in browser across SSR, SSG, prebuild, and standalone modes
- **WHEN** a main app with empty main `dependencies` registers an external worker package depending on third-party WASM/pure-Python packages and renders in Chromium
- **THEN** main-thread startup SHALL preserve zero-`micropip` `.zip` boot without downloading external worker archives or packages eagerly
- **THEN** invoking `use_worker()` SHALL fetch `worker_{slug}_deps-*.zip`, import the external worker entrypoint and its dependencies inside the `PyWorker`, and return RPC results with zero external CDN requests when `standalone=True`
