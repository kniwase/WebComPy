# Delta for cli

## MODIFIED Requirements

### Requirement: The init command shall scaffold a new project [REQ-CLI-003]

- **Boundary**: `api`

`python -m webcompy init` SHALL copy the project template into the current directory, creating `app/app.py`, an `app/static/` directory, an `app/__init__.py` directory marker, and one `webcompy_config.py` holding `config = WebComPyBuildConfig(app, ...)` with `WebComPyBuildConfig` imported from `webcompy_cli.config`.

#### Scenario: [API] Scaffolding a new project

- **WHEN** a developer runs `python -m webcompy init`
- **THEN** template files SHALL be copied to the current directory
- **AND** `app/__init__.py`, `app/app.py`, and `app/static/` SHALL be created (and `bootstrap.py` SHALL NOT be created)
- **AND** `webcompy_config.py` SHALL contain `from webcompy_cli.config import WebComPyBuildConfig`

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode [REQ-CLI-019]

- **Boundary**: `api`

The `start`, `generate`, and `prebuild` subcommands SHALL accept `--wheel-mode <mode>` where `<mode>` is `"bundled"` or `"split"`. The flag SHALL override `wheel_mode` for the invocation.

#### Scenario: [API] Overriding with --wheel-mode split

- **WHEN** a developer runs `python -m webcompy start --dev --wheel-mode split`
- **THEN** split mode SHALL be used regardless of the configured `wheel_mode`

### Requirement: The CLI shall accept --runtime-serving value flag [REQ-CLI-020]

- **Boundary**: `api`

The `start`, `generate`, `prebuild`, and `inspect serve` subcommands SHALL accept `--runtime-serving <mode>` where `<mode>` is `"cdn"` or `"local"`. The flag SHALL override `runtime_serving` for the invocation.

#### Scenario: [API] Overriding with --runtime-serving local

- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

### Requirement: Static site generation shall copy allow-listed resources to dist [REQ-CLI-024]

- **Boundary**: `contract`

Static generation SHALL copy every allow-listed resource to `{dist}/_webcompy-resource/{path}`, preserving package-relative paths, after `copy_static_files()` and after writing app packages, workers, WASM, and runtime assets in `materialize_build_assets()`. Non-allow-listed files SHALL NOT be copied.

#### Scenario: [Contract] Allow-listed resources appear in dist

- **WHEN** the allow-list contains `"templates/card.html"`, `"assets/icons/star.svg"`, and `"styles/main.css"` and static generation runs
- **THEN** `{dist}/_webcompy-resource/templates/card.html` SHALL exist
- **AND** `{dist}/_webcompy-resource/assets/icons/star.svg` SHALL exist
- **AND** `{dist}/_webcompy-resource/styles/main.css` SHALL exist
- **AND** each file's contents SHALL match the source

#### Scenario: [Contract] Non-allow-listed files are not copied

- **WHEN** the app package contains `secrets/credentials.json` and `webcompy_config.py` and neither path is in the allow-list
- **THEN** `{dist}/_webcompy-resource/secrets/credentials.json` SHALL NOT exist
- **AND** `{dist}/_webcompy-resource/webcompy_config.py` SHALL NOT exist

#### Scenario: [Contract] Static host serves the same URL

- **WHEN** the generated `dist/` directory is served over static HTTP
- **THEN** GET `{base_url}_webcompy-resource/templates/card.html` SHALL return `200` with the source file content

### Requirement: CLI flags shall override supported build config values [REQ-CLI-049]

- **Boundary**: `api`

CLI flags SHALL override the same-named `WebComPyBuildConfig` field per invocation; pairs set `True`/`False`. `--dev`/`--port`: start only. `--dist`/`--single-file`: generate only. `--config`: start/generate/prebuild/lock/inspect serve. Serve-all-deps pair, `--wasm-serving`, `--runtime-serving`, standalone pair, `--wheel-mode`: start/generate/prebuild; `--runtime-serving` also inspect serve.

#### Scenario: [API] Flags override configured build values for the session

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps --wasm-serving local --runtime-serving local`
- **THEN** `serve_all_deps` SHALL be `False`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `python -m webcompy generate --dist ./out --single-file` (without `--standalone`, which is mutually exclusive with `--single-file`)
- **THEN** `dist` SHALL be `"./out"` and `single_file` SHALL be `True` for the session
