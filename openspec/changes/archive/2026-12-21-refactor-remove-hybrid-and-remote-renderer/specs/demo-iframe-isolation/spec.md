# Delta Specification: demo-iframe-isolation

## REMOVED Requirements

### Requirement: Demo shell SHALL be a single static HTML with dynamic attribute injection
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: Demo shell SHALL be a single static HTML with dynamic PyScript injection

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
- **AND** if not found under `/_webcompy-app-package/`, hide `#webcompy-loading` and display a standalone guidance card linking back to the documentation examples page without initializing PyScript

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
