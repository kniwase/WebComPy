# project-config-testing Specification

## Purpose

Verification specification for project configuration: each requirement traces exactly one `REQ-PROJCFG-*` requirement to deterministic, environment-independent pass criteria exercisable with CPython unit tests, without a browser.

## Requirements

### Requirement: WebComPyBuildConfig prebuild and prerender verification [TEST-PROJCFG-001]

- **Traces**: `REQ-PROJCFG-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default prebuild_dir and prerender, invalid prerender WebComPyException, blank prebuild_dir WebComPyException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `prebuild_dir` defaults to `".webcompy-build"` and `prerender` defaults to `"none"`; a `prerender` outside `"none"`, `"static"`, and `"all"` or a blank `prebuild_dir` raises `WebComPyException`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a configuration is constructed with defaults, with `prerender="invalid"`, and with a blank `prebuild_dir`
- **THEN** the defaults SHALL equal `".webcompy-build"` and `"none"` and each invalid construction SHALL raise `WebComPyException`

### Requirement: Single main-thread runtime configuration verification [TEST-PROJCFG-002]

- **Traces**: `REQ-PROJCFG-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; absent runtime_mode attribute, runtime_mode keyword TypeError, --runtime-mode unrecognized CLI argument error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: no `runtime_mode` attribute exists on the configuration, the `runtime_mode` keyword argument raises `TypeError`, and `--runtime-mode` fails CLI parsing as an unrecognized argument.

#### Scenario: Traced requirement 002 holds

- **WHEN** `runtime_mode` is passed to `WebComPyBuildConfig` and `--runtime-mode` is passed to a CLI command
- **THEN** the keyword argument SHALL raise `TypeError` and CLI parsing SHALL fail with an unrecognized-argument error

### Requirement: Single-file mutual-exclusion verification [TEST-PROJCFG-003]

- **Traces**: `REQ-PROJCFG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; single_file mutual-exclusion WebComPyException (standalone/local/PWA/non-hash router), routerless/hash validation, start/prebuild warning ignore
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `single_file=True` with `standalone=True`, local `wasm_serving` or `runtime_serving`, `pwa.enabled=True`, or a non-`hash` router raises `WebComPyException`; routerless and `hash` configurations validate; `webcompy start` and `webcompy prebuild` warn and continue without single-file output.

#### Scenario: Traced requirement 003 holds

- **WHEN** `single_file=True` is combined with each incompatible option in turn and with a routerless app
- **THEN** each incompatible combination SHALL raise `WebComPyException` and the routerless combination SHALL validate

### Requirement: Configuration discovery verification [TEST-PROJCFG-004]

- **Traces**: `REQ-PROJCFG-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; explicit --config module import, default webcompy_config fallback, missing module or invalid config WebComPyCliException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an explicit `--config` module path is imported when given, otherwise the default `webcompy_config` module is imported, and a missing module or a missing or wrongly typed `config` raises `WebComPyCliException`.

#### Scenario: Traced requirement 004 holds

- **WHEN** discovery runs with an explicit module path, without a module path, and against a module with a missing or wrongly typed `config`
- **THEN** the named or default module SHALL be imported respectively and each invalid module SHALL raise `WebComPyCliException`
