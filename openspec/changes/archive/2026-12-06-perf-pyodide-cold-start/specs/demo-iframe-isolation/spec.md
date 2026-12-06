# Spec Delta

## MODIFIED Requirements

### Requirement: Demo shell SHALL be a single static HTML with dynamic attribute injection

A single static HTML file (`standard.html`) SHALL serve all demos by declaring `<script type="py">`, resolving the parent `"webcompy-"` archive URL (`files` keys or `packages`), `core.js`, `core.css`, and local `interpreter`/`lockFileURL`, setting `src` + `config`, and appending `<script type="module">` (`core.js`). For `.zip` archives with empty `extra`, `config` SHALL set `files: { [fwArchive]: "./*" }` without `packages`; with extra packages, `config` SHALL pair `files` with `packages`.

#### Scenario: App name is validated against a whitelist
- **WHEN** `standard.html?app=evil` is loaded
- **THEN** JS SHALL reject the app name
- **AND** display "Invalid app name."
- **AND** Pyodide SHALL NOT be initialized

#### Scenario: Wheel URL is resolved from parent DOM
- **WHEN** `standard.html` loads
- **THEN** JS SHALL access `window.parent.document.querySelector('script[type="py"][config]')`
- **AND** SHALL parse the JSON config and extract the framework archive URL containing `"webcompy-"` from `config.files` keys or `config.packages`
- **AND** if not found under `/_webcompy-app-package/`, display "Wheel URL not found."

#### Scenario: Parent runtime URLs are validated before injection
- **WHEN** `standard.html` loads with a valid app and wheel/framework archive URL
- **THEN** JS SHALL extract the parent `core.js` script `src` and `core.css` stylesheet `href`
- **AND** validate both against allowed prefixes (`/_webcompy-assets/<version>/...` or `https://pyscript.net/releases/<version>/...`)
- **AND** if a valid `core.js` URL is not found, display "Runtime URL not found." without loading PyScript

#### Scenario: Extra packages come from a hardcoded whitelist
- **WHEN** `?app=helloworld` is loaded under a `.whl` parent config
- **THEN** packages SHALL be `[wheel_url]`
- **WHEN** `?app=matplotlib_sample` is loaded under a `.whl` parent config
- **THEN** packages SHALL be `[wheel_url, "numpy", "matplotlib"]`

#### Scenario: Lightweight demo iframe inherits zip framework archive without packages
- **WHEN** `?app=helloworld` loads under a parent page delivering `webcompy-0+sha.<hash8>.zip`
- **THEN** the iframe config SHALL set `files` to `{ [fwArchive]: "./*" }` and SHALL omit `packages`

#### Scenario: Heavy demo iframe combines inherited zip framework archive with CDN packages
- **WHEN** `?app=matplotlib_sample` loads under a parent page delivering `webcompy-0+sha.<hash8>.zip`
- **THEN** the iframe config SHALL set `files` to `{ [fwArchive]: "./*" }` and `packages` to `["numpy", "matplotlib"]`

#### Scenario: PyScript config uses JSON via script attribute
- **WHEN** the `<script type="py">` element has its `config` attribute set
- **THEN** the value SHALL be a valid JSON string with `experimental_create_proxy`, either `packages`, `files`, or both depending on the inherited framework archive and `APP_PACKAGES`, and (for local-runtime lightweight demos) `interpreter` and `lockFileURL`
- **AND** SHALL NOT use `<py-config>` tags or TOML format

#### Scenario: DOM order ensures attributes are populated before PyScript
- **WHEN** the HTML is parsed
- **THEN** `<script type="py">` SHALL appear before the config-injecting inline `<script>`
- **AND** the inline `<script>` SHALL set `src` and `config` synchronously before appending `<script type="module" src="...">` so PyScript observes the populated attributes

### Requirement: Demo app code SHALL be loaded via src attribute

The `<script type="py">` SHALL have its `src` attribute set to `/_demos/{app}/app.py`. Demo application source files SHALL NOT be loaded via `files` mappings or inline Python code.

#### Scenario: app.py is loaded directly by PyScript
- **WHEN** the iframe's PyScript initializes
- **THEN** it SHALL fetch and execute `/_demos/{app}/app.py` via the `src` attribute
- **AND** `app.py` SHALL construct `WebComPyApp(root_component=...)` and call `app.run()` at module level
- **AND** the component SHALL render inside the iframe's `#webcompy-app` div

### Requirement: No files config in iframe

The iframe's PyScript `files` config SHALL NOT map demo application source files or demo data files (such as JSON fixtures); data file access SHALL use absolute HTTP URLs such as `HttpClient.get("/_demos/fetch_sample/sample.json")`. Only the inherited framework `.zip` archive (`{ [fwArchive]: "./*" }`) MAY appear in `files` when the parent page serves a `.zip` framework archive.

#### Scenario: Data files are accessed via absolute HTTP URLs
- **WHEN** the fetch sample demo runs
- **THEN** it SHALL use `HttpClient.get("/_demos/fetch_sample/sample.json")`
- **AND** SHALL NOT rely on PyScript's `files` virtual filesystem mapping for demo data files
