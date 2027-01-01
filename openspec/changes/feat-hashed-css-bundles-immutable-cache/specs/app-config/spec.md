## MODIFIED Requirements

### Requirement: Application configuration shall use type-safe dataclasses [REQ-CONFIG-001]

- **Boundary**: `api`

`WebComPyAppConfig` (browser settings), `WebComPyBuildConfig` (build settings), and `WebComPyServerConfig` (ASGI server settings) SHALL be dataclasses with the defaults stated in this specification. `WebComPyBuildConfig` SHALL take the app module as its first required argument and SHALL nest server settings in its `server` field.

#### Scenario: [API] Minimal application configuration defaults

- **WHEN** a developer creates `WebComPyAppConfig()` without arguments
- **THEN** `base_url` SHALL be `"/"`, `selector` SHALL be `"#webcompy-app"`, `profile` SHALL be `False`, `hydrate` SHALL be `True`, `scroll_restoration` SHALL be `True`, `scripts` SHALL be `[]`, `plugins` SHALL be `[]`, `theme` SHALL be `None`, `loading` SHALL be `None`, `compression_threshold` SHALL be `1024`, `on_error` SHALL be `None`, and `use_prose_style` SHALL be `True`

#### Scenario: [API] Build configuration derives app and package path

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where the app module file is `my_app/app.py` and the module attribute `app` holds the app instance
- **THEN** `app_package_path` SHALL be the `my_app` directory and `app` SHALL be that module attribute value
- **AND** `server` SHALL default to `WebComPyServerConfig()`

#### Scenario: [API] Passing configuration to WebComPyApp

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(base_url="/app/"))`
- **THEN** `app.config.base_url` SHALL be `"/app/"`
- **AND** the router SHALL use `"/app/"` as its base URL

### Requirement: WebComPyAppConfig shall contain only browser-relevant settings [REQ-CONFIG-003]

- **Boundary**: `api`

`WebComPyAppConfig` SHALL contain only `base_url`, `selector`, `profile`, `hydrate`, `scroll_restoration`, `scripts`, `plugins`, `theme`, `loading`, `compression_threshold`, `on_error`, and `use_prose_style`. It SHALL reject non-boolean `use_prose_style` values with `TypeError`, exclude build/dependency/worker/wheel fields, and import without server-only modules.

#### Scenario: [API] Minimal WebComPyAppConfig defaults

- **WHEN** a developer creates `WebComPyAppConfig()`
- **THEN** the defaults SHALL equal those stated in REQ-CONFIG-001

#### Scenario: [API] Custom selector stored

- **WHEN** a developer creates `WebComPyAppConfig(selector="#my-widget")`
- **THEN** `selector` SHALL be `"#my-widget"`

#### Scenario: [API] Non-boolean use_prose_style rejected

- **WHEN** a developer passes `use_prose_style="yes"` to `WebComPyAppConfig`
- **THEN** `TypeError` SHALL be raised

#### Scenario: [API] Browser-environment import loads no server-only modules

- **WHEN** a developer writes `from webcompy.app import WebComPyAppConfig` in a browser environment
- **THEN** the import SHALL succeed and `sys.modules` SHALL NOT contain `webcompy_cli` or `webcompy_server`

#### Scenario: [API] No build-only fields exposed

- **WHEN** a developer inspects a `WebComPyAppConfig()` instance
- **THEN** it SHALL NOT expose `dependencies`, `workers`, or `allow_secret_like_files` attributes
