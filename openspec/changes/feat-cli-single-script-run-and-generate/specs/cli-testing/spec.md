## MODIFIED Requirements

### Requirement: CLI flags shall override supported build config values verification [TEST-CLI-049]

- **Traces**: `REQ-CLI-049`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; flag overrides, bool pairs, `--standalone` exclusions, `run`/script `generate` overrides
- **Pass-Criteria**: SHALL hold: each flag overrides only its field; `run` and script `generate` honor listed overrides.

#### Scenario: Traced requirement 049 holds

- **WHEN** each subcommand is parsed with its table flags against opposite configured values
- **THEN** session fields SHALL equal the flag values exactly and no other session field SHALL change
- **AND** `--no-serve-all-deps` sets `serve_all_deps` `False`, `--standalone` sets `True` on non-single-file runs, `--single-file` sets `single_file` `True`, and `--standalone --single-file` raises `WebComPyException`.

## ADDED Requirements

### Requirement: Single-script run command verification [TEST-CLI-057]

- **Traces**: `REQ-CLI-057`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `run` flags (`--no-reload`, `--port`, `--dep`, build overrides), `--config` rejection, port boundary (`0`, `65536`), eager entrypoint validation
- **Pass-Criteria**: SHALL hold: `webcompy run` accepts documented flags without requiring `webcompy_config.py` or `pyproject.toml`; `--config` and out-of-range `--port` exit non-zero; invalid entrypoints fail before starting a server.

#### Scenario: Traced requirement 057 holds

- **WHEN** `webcompy run` is invoked with valid flags, `--config`, invalid `--port` values, and invalid script targets
- **THEN** exit codes, stderr diagnostics, and startup validation outcomes SHALL match the stated values exactly

### Requirement: Single-script generate output resolution verification [TEST-CLI-058]

- **Traces**: `REQ-CLI-058`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; project mode, `--out`/`--dep` rejection, `--config` rejection, `--out`+`--dist` conflict, `./<stem>.html`, `--out`, `--dist`, sibling safety, `--dist .` refusal
- **Pass-Criteria**: SHALL hold: every mode outputs the stated path, sibling files stay intact, and invalid targets exit non-zero without deleting files.

#### Scenario: Traced requirement 058 holds

- **WHEN** `webcompy generate` runs across project mode, single-script direct file, `--out`, `--dist`, SSG default, sibling-file directories, and rejected flag combinations
- **THEN** emitted paths, intact sibling file contents, and exit codes SHALL match the stated values exactly

### Requirement: Single-script target splitting and entrypoint resolution verification [TEST-CLI-059]

- **Traces**: `REQ-CLI-059`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; POSIX/Windows paths, invalid paths, `:Attr`, `app` priority, `@define_component()`/`@define_flow_component()`, imported exclusion, 0/2+ errors
- **Pass-Criteria**: SHALL hold: drive letters stay intact, `app` wins, single local components wrap while imports are skipped, and 0/2+/invalid cases raise `WebComPyCliException`.

#### Scenario: Traced requirement 059 holds

- **WHEN** targets and scripts covering explicit attributes, `app` priority, local and imported components, and invalid cases are resolved
- **THEN** parsed paths, selected entrypoints, rendered outputs, and error diagnostics SHALL match the stated values exactly

### Requirement: PEP 723 dependency parsing and host exclusion verification [TEST-CLI-060]

- **Traces**: `REQ-CLI-060`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; PEP 723 + `--dep` merge, dedup, 4 host packages excluded, empty `[]`, multi-block/bad TOML/non-list errors, non-script ignored
- **Pass-Criteria**: SHALL hold: merged deps keep order without duplicates or host packages; filtered-empty equals `[]`; invalid or duplicate `script` blocks raise `WebComPyCliException`.

#### Scenario: Traced requirement 060 holds

- **WHEN** scripts with valid, empty, multi-block, malformed, non-list, and non-script metadata blocks are parsed with `--dep` values
- **THEN** resolved dependency lists and raised exceptions SHALL match the stated values exactly

### Requirement: PEP 723 tool.webcompy config validation and precedence verification [TEST-CLI-061]

- **Traces**: `REQ-CLI-061`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 9 valid keys, unknown/wrong-type/`bool` `port`/bounds/empty/conflict errors, CLI precedence, cross-source `out`/`dist`, `out`+`single_file=False`
- **Pass-Criteria**: SHALL hold: precedence is `CLI > [tool.webcompy] > defaults`, cross-source overrides succeed, and invalid configs raise `WebComPyCliException`.

#### Scenario: Traced requirement 061 holds

- **WHEN** scripts declaring valid, conflicting, unknown, and ill-typed `[tool.webcompy]` tables are resolved with and without CLI overrides
- **THEN** resolved configuration values and error diagnostics SHALL match the stated values exactly

### Requirement: Single-script staging isolation and cache separation verification [TEST-CLI-062]

- **Traces**: `REQ-CLI-062`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; OS cache dir across Linux/macOS/Windows, lockfile isolation, sibling `.env` ignored, no `pyproject.toml`, cleanup on exit/error
- **Pass-Criteria**: SHALL hold: cache uses platform user cache, lockfile stays in staging, sibling `.env` passes, CWD stays clean, and staging is removed after exit.

#### Scenario: Traced requirement 062 holds

- **WHEN** single-script builds run with a sibling `.env`, no `pyproject.toml`, and controlled platform cache environment variables across success and failure paths
- **THEN** cache paths, lockfile isolation, exit outcomes, and post-exit staging removal SHALL match the stated values exactly

### Requirement: Single-script hot reload scoping and re-parsing verification [TEST-CLI-063]

- **Traces**: `REQ-CLI-063`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `reload_dirs` equals `[script_parent]`, `reload_includes` equals `[script_name]`, script edit triggers re-copy and PEP 723 re-parse, startup `port` remains locked across reload
- **Pass-Criteria**: SHALL hold: reloader receives exact parent dir and filename filter; editing the script and re-invoking the dev app factory reflects updated markup and non-port metadata while keeping `port` equal to startup value.

#### Scenario: Traced requirement 063 holds

- **WHEN** `webcompy run` launches with reload enabled and the script is modified with new content and `[tool.webcompy]` values before rebuilding the dev app
- **THEN** reloader watch arguments, rebuilt app output, and locked port SHALL match the stated values exactly
