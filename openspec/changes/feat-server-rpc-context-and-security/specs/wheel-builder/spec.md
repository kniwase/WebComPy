## ADDED Requirements

### Requirement: Wheel and zip payload collection SHALL reject forbidden secret archive paths unless explicitly allow-listed

`_collect_package_files` and `_collect_multi_package_payload` (used by `make_webcompy_app_package`, `make_webcompy_app_zip`, `make_worker_deps_zip`, `make_wheel`, and `make_bundled_wheel`) SHALL check every collected archive path against default forbidden secret patterns (`connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*credentials*.json`) and raise `WebComPyException` before writing any archive unless matched by `allow_secret_like_files`.

#### Scenario: Direct wheel or zip builder invocation rejects package_data or extra_files matching secret patterns

- **WHEN** `make_webcompy_app_package`, `make_webcompy_app_zip`, or `make_worker_deps_zip` is invoked on a package whose collected entries include `my_app/connections.toml` or `my_app/keys/private.p8` without an explicit `allow_secret_like_files` match
- **THEN** the builder SHALL raise `WebComPyException` and SHALL NOT emit the `.whl` or `.zip` file on disk
