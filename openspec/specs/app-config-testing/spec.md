# app-config-testing Specification

## Purpose

Verification specification for `app-config`: each requirement traces exactly one `REQ-CONFIG-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed configs and fake app modules, without a browser or network access.

## Requirements

### Requirement: dataclass defaults verification [TEST-CONFIG-001]
- **Traces**: `REQ-CONFIG-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; WebComPyAppConfig defaults, build config app/app_package_path derivation, router base_url propagation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebComPyAppConfig()` field values equal the stated defaults; a build config from a fake module derives `app` and `app_package_path` from that module.

#### Scenario: Traced requirement 001 holds
- **WHEN** the api behavior for dataclass defaults is exercised through the public config API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: base_url normalization verification [TEST-CONFIG-002]
- **Traces**: `REQ-CONFIG-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; bare/leading/trailing/both-slash path normalization, empty and root slash normalization
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"myapp"`, `"/myapp"`, `"myapp/"`, `"/myapp/"` normalize to `"/myapp/"`; `""` and `"/"` normalize to `"/"`.

#### Scenario: Traced requirement 002 holds
- **WHEN** each listed base_url input is passed to `WebComPyAppConfig`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: browser-relevant fields verification [TEST-CONFIG-003]
- **Traces**: `REQ-CONFIG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser-only field set, excluded build/worker/secret fields, fresh-interpreter import isolation from server modules
- **Pass-Criteria**: The traced behavior SHALL hold exactly: field set equals the stated browser fields; `dependencies`, `workers`, and `allow_secret_like_files` are absent; importing `webcompy.app` adds no `webcompy_cli` or `webcompy_server` module.

#### Scenario: Traced requirement 003 holds
- **WHEN** a fresh interpreter imports `WebComPyAppConfig` from `webcompy.app` and inspects the instance
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: build config defaults verification [TEST-CONFIG-004]
- **Traces**: `REQ-CONFIG-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; build config literal defaults, custom app_var selection, nested server config, workers mapping retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: every stated default equals its literal value; custom `app_var` selects that attribute; nested server values and the workers mapping are retained unchanged.

#### Scenario: Traced requirement 004 holds
- **WHEN** build configs are constructed from a fake app module with default, custom `app_var`, nested server, and workers arguments
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: server config verification [TEST-CONFIG-005]
- **Traces**: `REQ-CONFIG-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; WebComPyServerConfig default fields, webcompy.app ImportError boundary, webcompy_cli.config import success
- **Pass-Criteria**: The traced behavior SHALL hold exactly: defaults are `8080`, `False`, `None`, `()`; import from `webcompy.app` raises `ImportError`; import from `webcompy_cli.config` succeeds.

#### Scenario: Traced requirement 005 holds
- **WHEN** `WebComPyServerConfig()` is constructed and both import paths are attempted
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: run selector verification [TEST-CONFIG-006]
- **Traces**: `REQ-CONFIG-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default config selector fallback, custom config selector, per-call explicit selector argument override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with no argument the mount selector equals `config.selector`; an explicit argument equals the argument value for that call.

#### Scenario: Traced requirement 006 holds
- **WHEN** the selector resolution for default, custom-config, and explicit-argument calls is observed
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: app init signature verification [TEST-CONFIG-007]
- **Traces**: `REQ-CONFIG-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; config-only profile=True and hydrate=False, direct WebComPyApp init profile TypeError rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `profile=True` or `hydrate=False` via config takes effect; passing `profile=True` to `WebComPyApp.__init__` raises `TypeError`.

#### Scenario: Traced requirement 007 holds
- **WHEN** apps are constructed via config-only settings and via a direct `profile` keyword
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: hydrate gating verification [TEST-CONFIG-008]
- **Traces**: `REQ-CONFIG-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; hydrate=True in live-client vs non-live-client contexts, hydrate=False in live-client, per-context evaluation without mutation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: effective hydration is `True` only for `hydrate=True` inside a live-client context, and `False` in every other context combination, without shared-state mutation.

#### Scenario: Traced requirement 008 holds
- **WHEN** the effective hydration value is read across live-client and non-live-client contexts for both config values
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SSR selector HTML verification [TEST-CONFIG-009]
- **Traces**: `REQ-CONFIG-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default selector mount id, custom selector mount id with leading hash stripped
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated HTML contains `<div id="webcompy-app">` by default and `<div id="my-widget">` for the custom selector, with no `#` in the id.

#### Scenario: Traced requirement 009 holds
- **WHEN** SSR/SSG HTML is generated under both selectors
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: library imports verification [TEST-CONFIG-010]
- **Traces**: `REQ-CONFIG-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; minimal webcompy.app library import flow, absence of webcompy_cli and webcompy_server in sys.modules
- **Pass-Criteria**: The traced behavior SHALL hold exactly: constructing and running an app from `webcompy.app` imports leaves `webcompy_cli` and `webcompy_server` absent from `sys.modules`.

#### Scenario: Traced requirement 010 holds
- **WHEN** a fresh interpreter performs the minimal `webcompy.app` library flow with fake ports
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: assets absence verification [TEST-CONFIG-011]
- **Traces**: `REQ-CONFIG-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; build config assets keyword TypeError rejection, absent assets AttributeError on instance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: passing `assets=` raises `TypeError` naming the unexpected keyword; reading `config.assets` raises `AttributeError`.

#### Scenario: Traced requirement 011 holds
- **WHEN** a build config is constructed with `assets=` and read back without it
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: dependencies resolution verification [TEST-CONFIG-012]
- **Traces**: `REQ-CONFIG-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dependencies=None manifest group auto-population, explicit dependency list precedence without manifest read
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `dependencies=None` with group `"browser"` resolves to the manifest list verbatim; an explicit list resolves unchanged with no manifest read.

#### Scenario: Traced requirement 012 holds
- **WHEN** dependency resolution runs against a fixture manifest for both cases
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: dependencies_from selection verification [TEST-CONFIG-013]
- **Traces**: `REQ-CONFIG-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default dependencies_from=None selecting project.dependencies, named group selecting optional-dependencies
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default `None` selects `[project.dependencies]`; `"browser"` selects `[project.optional-dependencies.browser]`; field default is `None`.

#### Scenario: Traced requirement 013 holds
- **WHEN** resolution runs with default and named `dependencies_from` against a fixture manifest
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: serve_all_deps bundling verification [TEST-CONFIG-014]
- **Traces**: `REQ-CONFIG-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; serve_all_deps=True wheel bundling, serve_all_deps=False manifest plain package listing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `True` the pure-Python CDN package is in the wheel file set; with `False` it is absent from the wheel and present as a plain name in `#wc-manifest.pyodide.packages`.

#### Scenario: Traced requirement 014 holds
- **WHEN** wheel contents and package names are inspected for both flag values against a fixture CDN package
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: wasm_serving verification [TEST-CONFIG-015]
- **Traces**: `REQ-CONFIG-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default wasm_serving cdn resolution, explicit local wasm_serving retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default construction resolves `wasm_serving` to `"cdn"`; explicit `"local"` retains `"local"`.

#### Scenario: Traced requirement 015 holds
- **WHEN** build configs are constructed with no argument and with `"local"`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: runtime_serving verification [TEST-CONFIG-016]
- **Traces**: `REQ-CONFIG-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default runtime_serving cdn resolution, explicit local runtime_serving retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default construction resolves `runtime_serving` to `"cdn"`; explicit `"local"` retains `"local"`.

#### Scenario: Traced requirement 016 holds
- **WHEN** build configs are constructed with no argument and with `"local"`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: standalone resolution verification [TEST-CONFIG-017]
- **Traces**: `REQ-CONFIG-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; standalone=True local serving defaults, explicit wasm_serving override precedence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `standalone=True` yields `serve_all_deps=True` and both servings `"local"`; explicit `wasm_serving="cdn"` remains `"cdn"`.

#### Scenario: Traced requirement 017 holds
- **WHEN** build configs are constructed with `standalone=True` alone and with an explicit serving override
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: wheel_mode verification [TEST-CONFIG-018]
- **Traces**: `REQ-CONFIG-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default bundled single wheel, split mode dual framework and app wheels
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `"bundled"` producing one wheel; `"split"` produces exactly the framework wheel and the app wheel.

#### Scenario: Traced requirement 018 holds
- **WHEN** wheel file sets are listed for both modes against fixture packages
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: plugins field verification [TEST-CONFIG-019]
- **Traces**: `REQ-CONFIG-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default empty plugins list, module:Class plugin discovery and initialization at app construction
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `[]`; a `"module:Class"` entry results in that class being discovered and initialized during app construction.

#### Scenario: Traced requirement 019 holds
- **WHEN** an app is constructed with a fixture plugin entry
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: scripts field verification [TEST-CONFIG-020]
- **Traces**: `REQ-CONFIG-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default empty scripts list, PluginScript webcompy.app import and field retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `scripts` defaults to `[]`; `PluginScript` imports from `webcompy.app` and retains attrs, body, condition, head, and pre-paint values.

#### Scenario: Traced requirement 020 holds
- **WHEN** the default is read and a fully specified `PluginScript` is constructed
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: lockfile_sync_config verification [TEST-CONFIG-021]
- **Traces**: `REQ-CONFIG-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; omitted lockfile_sync_config None default, LockfileSyncConfig field defaults and explicit value retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: omitted field is `None`; `LockfileSyncConfig` defaults are both `None`; explicit values are retained verbatim.

#### Scenario: Traced requirement 021 holds
- **WHEN** build configs are constructed with and without `lockfile_sync_config`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: bootstrap ports verification [TEST-CONFIG-022]
- **Traces**: `REQ-CONFIG-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unprovisioned app constructor state, browser vs server RenderContext port provisioning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebComPyApp.__init__` leaves ports unprovisioned, while `create_render_context()` provisions browser or server port classes per environment so `inject()` succeeds during root rendering.

#### Scenario: Traced requirement 022 holds
- **WHEN** apps are constructed and render contexts are created under browser and server fakes whose root component injects all four ports
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: theme config verification [TEST-CONFIG-023]

- **Traces**: `REQ-CONFIG-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; partial dict defaults, invalid value/unknown key `ValueError`, wrong-type `TypeError`, `persist=False` no-cookie toggle, zero `data-theme`
- **Pass-Criteria**: SHALL fill `default="system"`, `persist=True`, `preset="default"`, `density="comfortable"`; raise `ValueError`/`TypeError` on bad values/keys/types; skip cookie on `persist=False`.

#### Scenario: Traced requirement 023 holds

- **WHEN** partial, preset/density, invalid, unknown-key, and wrong-type theme configs are constructed and a toggle runs under both persist values with a fake cookie store
- **THEN** every stated pass criterion SHALL hold with exact value equality and exception types

### Requirement: compression threshold verification [TEST-CONFIG-024]
- **Traces**: `REQ-CONFIG-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default 1024-byte compression threshold, above/below threshold payloads, None and 0 disabled compression, custom 4096 threshold
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `1024`; payloads compress only when serialized length exceeds the threshold; `None` and `0` never compress.

#### Scenario: Traced requirement 024 holds
- **WHEN** payloads of sizes bracketing 1024 and 4096 are generated under default, `None`, `0`, and `4096` settings
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: on_error handler verification [TEST-CONFIG-025]
- **Traces**: `REQ-CONFIG-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; configured on_error single invocation, None default logging, raising on_error containment
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a configured handler receives each uncontained exception exactly once; with `None` the error is logged; a raising handler logs and does not propagate.

#### Scenario: Traced requirement 025 holds
- **WHEN** faults are raised under configured, default, and raising-handler configurations
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: scroll_restoration verification [TEST-CONFIG-026]
- **Traces**: `REQ-CONFIG-026`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default scroll_restoration=True active save/restore, False opt-out zero history writes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `True` with save/restore active; `False` performs zero writes to `history.scrollRestoration` and zero saved positions.

#### Scenario: Traced requirement 026 holds
- **WHEN** navigation runs under both flag values against a fake history
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: loading config verification [TEST-CONFIG-027]
- **Traces**: `REQ-CONFIG-027`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; empty dict normalization defaults, invalid mode/unknown key ValueError, invalid int/bool TypeError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `{}` normalizes to the stated defaults; invalid mode and unknown key raise `ValueError`; int and bool type violations raise `TypeError`.

#### Scenario: Traced requirement 027 holds
- **WHEN** the valid and each invalid loading dict is constructed
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: resource_transfer verification [TEST-CONFIG-028]
- **Traces**: `REQ-CONFIG-028`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default used per-page payload transfer, all-text full allow-list embedding, invalid mode validation error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `"used"` with per-page payloads limited to loaded resources; `"all-text"` embeds the full allow-list per page; invalid value raises an error naming value and valid modes.

#### Scenario: Traced requirement 028 holds
- **WHEN** SSG runs under both modes and construction runs with an invalid mode against fixture resources
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: CLI flag overrides verification [TEST-CONFIG-029]
- **Traces**: `REQ-CONFIG-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; session CLI build-config overrides, negated --no-serve-all-deps False override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each listed flag sets its build config field to the flag value for the session, including `--no-serve-all-deps` yielding `False`.

#### Scenario: Traced requirement 029 holds
- **WHEN** each flag is parsed against a fixture build config
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: single-file flag verification [TEST-CONFIG-030]
- **Traces**: `REQ-CONFIG-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; --single-file session True override, omitted flag preserving configured value
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--single-file` sets `single_file` to `True` for the session; without the flag the configured value is unchanged.

#### Scenario: Traced requirement 030 holds
- **WHEN** generate arguments are parsed with and without `--single-file`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: worker dependencies verification [TEST-CONFIG-031]
- **Traces**: `REQ-CONFIG-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; WorkerBuildConfig None defaults, explicit worker deps vs manifest group, mutually exclusive WebComPyCliException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: defaults are all `None`; explicit deps resolve verbatim for that worker only; group name resolves from the stated manifest section; both set raises `WebComPyCliException`.

#### Scenario: Traced requirement 031 holds
- **WHEN** worker configs with explicit deps, a group name, and both fields are resolved against fixture manifests
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: worker package_path verification [TEST-CONFIG-032]
- **Traces**: `REQ-CONFIG-032`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; direct/src/flat pure-Python package layouts, missing/ambiguous/overlapping/reserved/native-binary WebComPyCliException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each valid layout yields its package name and directory; missing, ambiguous, overlapping, reserved-name, and native-binary targets each raise `WebComPyCliException`.

#### Scenario: Traced requirement 032 holds
- **WHEN** resolution runs over fixture directories covering each valid layout and each rejection category
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: allow_secret_like_files verification [TEST-CONFIG-033]
- **Traces**: `REQ-CONFIG-033`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; empty tuple default, list-to-tuple normalization, bare str WebComPyException, WebComPyAppConfig field absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `()`; a list input normalizes to the equal tuple; a bare `str` raises `WebComPyException`; `WebComPyAppConfig` has no such attribute.

#### Scenario: Traced requirement 033 holds
- **WHEN** build configs are constructed with default, list, and bare-string inputs
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: server plugins factory verification [TEST-CONFIG-034]
- **Traces**: `REQ-CONFIG-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; empty tuple default, lazy callable factory stored uninvoked, sequence identity retention, WebComPyAppConfig isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default is `()`; a callable is stored by identity without invoking it; a sequence is stored unchanged; `WebComPyAppConfig.plugins` is unaffected.

#### Scenario: Traced requirement 034 holds
- **WHEN** configs are constructed with a counting factory and with a sequence
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: config import separation verification [TEST-CONFIG-035]
- **Traces**: `REQ-CONFIG-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser wheel exclusion of CLI/server packages, server import CLI absence, legacy path ImportError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser wheel file set contains no `webcompy_cli` or `webcompy_server` files; server runtime import leaves `webcompy_cli` absent; legacy-path import raises `ImportError`.

#### Scenario: Traced requirement 035 holds
- **WHEN** a fixture browser wheel is listed and both import flows run in fresh interpreters
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: workers wiring verification [TEST-CONFIG-036]
- **Traces**: `REQ-CONFIG-036`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; registered worker mapping retention, unregistered worker key WebComPyCliException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a registered-name mapping is retained verbatim; an unregistered key raises `WebComPyCliException` naming that key at resolution.

#### Scenario: Traced requirement 036 holds
- **WHEN** resolution runs with a registered fixture worker and with an unknown key
- **THEN** every stated pass criterion SHALL hold with exact value equality
