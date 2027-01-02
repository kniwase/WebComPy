## MODIFIED Requirements

### Requirement: CLI flags shall override supported build config values [REQ-CLI-049]

- **Boundary**: `api`

CLI flags SHALL override same-named build config fields per invocation. `--dev`: start. `--port`: start/run. `--dist`/`--single-file`: generate. `--config`: start/generate (project)/prebuild/lock/inspect serve. `--dep`: run/generate (script). `--out`: generate (script). Build overrides: start/run/generate/prebuild (`--runtime-serving` also inspect serve).

#### Scenario: [API] Flags override configured build values for the session

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps --wasm-serving local --runtime-serving local`
- **THEN** `serve_all_deps` SHALL be `False`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `python -m webcompy generate --dist ./out --single-file` (without `--standalone`, which is mutually exclusive with `--single-file`)
- **THEN** `dist` SHALL be `"./out"` and `single_file` SHALL be `True` for the session

#### Scenario: [API] Run and single-script generate flags apply override precedence

- **WHEN** a developer runs `webcompy run app.py --port 9001 --no-serve-all-deps --wheel-mode split`
- **THEN** the session SHALL use port `9001`, `serve_all_deps=False`, and `wheel_mode="split"`
- **WHEN** a developer runs `webcompy generate app.py --single-file --out report.html --dep httpx`
- **THEN** the session SHALL apply `single_file=True`, direct output file `report.html`, and extra dependency `httpx`

## ADDED Requirements

### Requirement: The run command shall launch a zero-config dev server for a single Python script [REQ-CLI-057]

- **Boundary**: `api`

`webcompy run <target>` SHALL serve a single Python script (`<script.py>` or `<script.py>:<attr>`) in dev mode with hot reload enabled by default, without requiring a project config file or `pyproject.toml`. It SHALL accept `--no-reload`, `--port <1..65535>`, repeatable `--dep <pkg>`, and build-override flags, and SHALL reject `--config`.

#### Scenario: [API] Valid single-script run validates entrypoint and honors flags

- **WHEN** a developer runs `webcompy run app.py --port 9123 --no-reload --dep numpy`
- **THEN** the CLI SHALL validate the entrypoint before starting the server, disable hot reload, bind port `9123`, and include `numpy` in resolved dependencies

#### Scenario: [API] Run rejects --config and out-of-range --port

- **WHEN** a developer runs `webcompy run app.py --config my.config` or `webcompy run app.py --port 0` or `webcompy run app.py --port 70000`
- **THEN** the CLI SHALL exit non-zero via argument error without starting a server

### Requirement: The generate command shall support single-script builds with safe output resolution [REQ-CLI-058]

- **Boundary**: `api`

`webcompy generate [target]` SHALL preserve project mode when `target` is omitted and reject `--out`/`--dep` there. With `target`, it SHALL reject `--config` and same-source `--out`+`--dist`, resolve relative paths from CWD, default `single_file` to `./<stem>.html`, and never wipe direct-file parents or CWD/ancestors/root.

#### Scenario: [API] Single-script direct file output preserves sibling files

- **WHEN** `webcompy generate app.py --single-file` runs in a directory containing an unrelated sibling file
- **THEN** `./app.html` SHALL be created, `./dist` SHALL NOT be created, and the sibling file SHALL remain intact

#### Scenario: [API] Custom --out creates parent directories without removing sibling files

- **WHEN** `webcompy generate app.py --single-file --out reports/out.html` runs and `reports/keep.txt` already exists
- **THEN** `./reports/out.html` SHALL be written and `./reports/keep.txt` SHALL remain intact

#### Scenario: [API] Single-script directory output guards dangerous targets and validates exclusions

- **WHEN** `webcompy generate app.py --dist .`, `webcompy generate app.py --config cfg`, `webcompy generate --out a.html`, `webcompy generate --dep httpx`, or `webcompy generate app.py --single-file --out a.html --dist b` runs
- **THEN** the CLI SHALL exit non-zero before removing any directory or writing any output file

### Requirement: Single-script targets shall preserve drive letters and auto-resolve entrypoints [REQ-CLI-059]

- **Boundary**: `api`

Target parsing SHALL split `<script.py>:<attr>` without splitting Windows drive letters (such as `C:\path\app.py`), verifying an existing `.py` file. With `:Attr`, only `WebComPyApp` or `ComponentGenerator` SHALL be accepted. Without `:Attr`, `app` (`WebComPyApp`) SHALL take priority; otherwise exactly one script-defined `ComponentGenerator` (from `@define_component()` or `@define_flow_component()`) SHALL be wrapped into `WebComPyApp`, ignoring imported components.

#### Scenario: [API] Explicit attribute and Windows path parsing

- **WHEN** targets `C:\work\app.py`, `C:\work\app.py:MyApp`, and `app.py:Dashboard` are parsed
- **THEN** drive letters SHALL stay attached to the script path and explicit attributes SHALL be extracted as `MyApp` and `Dashboard`
- **WHEN** the target path does not exist, is a directory, is not a `.py` file, or ends with an empty attribute after `:`
- **THEN** the CLI SHALL raise `WebComPyCliException`

#### Scenario: [API] Implicit entrypoint priority and imported component exclusion

- **WHEN** a script defines `app = WebComPyApp(...)` alongside component generators
- **THEN** `app` SHALL be selected
- **WHEN** a script imports a `ComponentGenerator` from another module and defines exactly one local `@define_component()` or `@define_flow_component()` component
- **THEN** only the local component SHALL be selected and wrapped into `WebComPyApp`

#### Scenario: [API] Missing, invalid, or ambiguous entrypoints fail clearly

- **WHEN** a script defines zero eligible entrypoints, two or more local components without `app`, or an explicit attribute with a non-app/non-component value
- **THEN** the CLI SHALL raise `WebComPyCliException` describing the failure and listing candidate names when ambiguous

### Requirement: Single-script mode shall parse PEP 723 dependencies and exclude host packages [REQ-CLI-060]

- **Boundary**: `api`

Single-script mode SHALL parse `# /// script` TOML blocks, failing on multiple `script` blocks, malformed TOML, or non-string-list `dependencies`. It SHALL merge `dependencies` with `--dep`, deduplicate in order by normalized name, exclude `webcompy`, `webcompy-cli`, `webcompy-server`, and `webcompy-testing`, and pass specifier-stripped lowercase names (even `[]`) to build config.

#### Scenario: [API] Merging, deduplicating, and stripping host packages

- **WHEN** a script declares `["webcompy", "NumPy>=1.26", "webcompy_cli", "httpx"]` and `--dep numpy --dep webcompy-server --dep webcompy-testing --dep pandas` is passed
- **THEN** resolved dependencies SHALL preserve first-seen order without duplicates or host packages, yielding `["NumPy>=1.26", "httpx", "pandas"]`
- **WHEN** no dependencies remain after filtering
- **THEN** the build configuration SHALL receive an explicit empty list `[]`

#### Scenario: [API] Invalid PEP 723 script blocks fail closed

- **WHEN** a script contains two `# /// script` blocks, malformed TOML, or `dependencies = "numpy"`
- **THEN** parsing SHALL raise `WebComPyCliException`
- **WHEN** a script contains a non-script metadata block such as `# /// other`
- **THEN** that block SHALL be ignored

### Requirement: Single-script mode shall validate PEP 723 tool.webcompy configuration with CLI precedence [REQ-CLI-061]

- **Boundary**: `api`

`[tool.webcompy]` inside `# /// script` SHALL accept only `dist`, `out`, `single_file`, `port`, `serve_all_deps`, `wasm_serving`, `runtime_serving`, `standalone`, and `wheel_mode`, failing closed on unknown keys, wrong types (incl. `bool` `port`), out-of-range `port`, empty strings, or same-table `out`+`dist`. Precedence is `CLI > [tool.webcompy] > defaults`; cross-source `out`/`dist` override is allowed, and `out` with `single_file=False` fails.

#### Scenario: [API] Precedence and cross-source out/dist override

- **WHEN** `[tool.webcompy]` sets `dist = "public"` and CLI passes `--single-file --out report.html`
- **THEN** output SHALL resolve to direct file `./report.html`
- **WHEN** `[tool.webcompy]` sets `out = "report.html"` and CLI passes `--single-file --dist build`
- **THEN** output SHALL resolve to directory `./build/index.html`

#### Scenario: [API] Unknown keys, invalid types, and incompatible combinations fail closed

- **WHEN** `[tool.webcompy]` contains an unknown key, `port = true`, `port = 0`, `dist = ""`, `wasm_serving = "invalid"`, or both `out` and `dist`, or resolves `out` with `single_file = false`
- **THEN** parsing or config resolution SHALL raise `WebComPyCliException`

### Requirement: Single-script execution shall isolate staging and cache directories from CWD [REQ-CLI-062]

- **Boundary**: `contract`

Single-script execution and generation SHALL stage a verbatim copy of the script plus a pure-`webcompy` wrapper module inside a temporary directory, store cached wheels/runtime assets in the OS user cache directory, isolate the lockfile inside the temporary staging root, avoid loading sibling `.env` files or writing artifacts into the script directory or CWD, and delete the temporary staging directory on exit (including errors).

#### Scenario: [Contract] Staging isolation, OS cache placement, and cleanup

- **WHEN** a single script runs or builds from a directory containing a sibling `.env` file and no `pyproject.toml`
- **THEN** cached assets SHALL resolve inside the OS user cache directory, the lockfile SHALL resolve inside the temporary staging directory, no sibling `.env` SHALL be copied or trigger secret failure, no sibling artifacts SHALL be left in CWD, and the temporary staging directory SHALL be removed upon completion or error

### Requirement: Single-script hot reload shall watch only the target script and re-parse metadata [REQ-CLI-063]

- **Boundary**: `api`

With reload enabled (default), `webcompy run <target>` SHALL watch only the target script file without requiring optional file-watcher packages, ignoring edits to sibling or nested files. On each reload, it SHALL re-copy the script into staging, re-parse PEP 723 `dependencies` and `[tool.webcompy]` options from that staged snapshot, rebuild the staged app, and keep the listening `port` fixed to the startup value.

#### Scenario: [API] Reloader targets only the script file and applies updated metadata on reload

- **WHEN** `webcompy run app.py --port 9005` launches with reload enabled and a sibling Python file is edited
- **THEN** no reload SHALL be triggered
- **WHEN** `app.py` is subsequently updated with new markup and updated PEP 723 `[tool.webcompy]` values (including a different `port`) and the dev app factory executes again
- **THEN** the reload SHALL trigger, the rebuilt app SHALL serve the updated markup and non-port options, and the listening port SHALL remain locked at `9005`
