## ADDED Requirements

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files

`webcompy_cli` SHALL scan `app_package_path`, `static_files_dir`, `resource_allow_list`, and external `WorkerBuildConfig.package_path` directories across `start`, `generate`, and `prebuild` in both `runtime_mode`s, aborting with `WebComPyCliException` on `connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, or `*credentials*.json` unless matched by `allow_secret_like_files` (allowing `*.db` fixtures and pruning `.venv`/`venv`/build dirs).

#### Scenario: Secret or credential file inside app_package_path, static_files_dir, or external worker package aborts build fail-closed

- **WHEN** `connections.toml`, `.webcompy/connections.toml`, `.env.production`, `rsa_key.p8`, `cert.pem`, or `gcp-credentials.json` is placed inside `app_package_path`, `static_files_dir`, or an external `WorkerBuildConfig.package_path` directory and `resolve_build_artifacts`, `generate_static_site`, `prebuild_app` (including `--emit-python`), or `create_asgi_app` is invoked in either `pyodide` or `micropython-worker` mode
- **THEN** `WebComPyCliException` SHALL be raised naming the offending relative path and remediation guidance
- **AND** no finalized `dist/` or `prebuild_dir` output SHALL contain the secret file

#### Scenario: Project-root connections.toml outside app_package_path, virtualenv CA certs, and SQLite .db fixtures succeed

- **WHEN** `connections.toml` lives at the project root outside `app_package_path`, `app_package_path/.venv/lib/certifi/cacert.pem` exists inside a local virtual environment (alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*`), and `app_package_path/fixtures/seed.db` is present
- **THEN** the secret guard SHALL pass without false positives

#### Scenario: Pinpoint allow_secret_like_files opt-out permits intentional non-secret fixtures only

- **WHEN** `app_package_path` contains both `fixtures/mock_credentials.json` and `prod_key.pem`, and `WebComPyBuildConfig(..., allow_secret_like_files=("fixtures/mock_credentials.json",))` is configured
- **THEN** `fixtures/mock_credentials.json` SHALL be permitted while `prod_key.pem` SHALL still fail closed with `WebComPyCliException`
