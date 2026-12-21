# Delta Specification: doc-spec-references

## MODIFIED Requirements

### Requirement: Checker script shall validate spec references and retired names
The stdlib-only checker (`scripts/check-doc-spec-refs.py`) SHALL scan universal docs (`AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `README.md`, `README.ja.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/*/SKILL.md`, `docs_app/documents/*.md`, and `docs_app/llms_preamble.md`) to verify every `openspec/specs/<name>` reference resolves to an active canonical spec (excluding retired `micropython-renderer` and `remote-dom-protocol`) and no retired API name appears (including retired hybrid/remote symbols such as `WorkerAppRenderContext`, `boot_worker_app`, `run_app_worker`, `InMemoryRemoteTransport`, `RemoteTransport`, `RemoteDOMError`, `RemoteCustomElementPort`, `RemoteScrollManager`, `RemoteStoragePort`, `RemoteDownloadPort`, `MessagePortRemoteTransport`, and `micropython-worker`). It SHALL exit non-zero when any violation is found.

#### Scenario: Dangling spec reference
- **WHEN** a universal doc references `openspec/specs/does-not-exist/spec.md`
- **THEN** the checker SHALL fail and list the missing spec path

#### Scenario: All references resolve and no retired names present
- **WHEN** every spec reference in the universal docs resolves and no retired API name remains
- **THEN** the checker SHALL exit success with no findings

#### Scenario: Retired API name or dangling spec reference in llms preamble
- **WHEN** `docs_app/llms_preamble.md` contains a retired API name or dangling `openspec/specs/` reference
- **THEN** `scripts/check-doc-spec-refs.py` SHALL report a violation naming `docs_app/llms_preamble.md` and exit non-zero

#### Scenario: Dangling reference to retired spec fails validation
- **WHEN** `AGENTS.md` or `.agents/skills/webcompy-browser-development/SKILL.md` references retired `micropython-renderer` or `remote-dom-protocol`
- **THEN** `python3 scripts/check-doc-spec-refs.py` exits non-zero and reports the dangling spec reference

#### Scenario: Documentation spec reference check passes after hybrid retirement
- **WHEN** `python3 scripts/check-doc-spec-refs.py` is executed after removing `micropython-renderer` and `remote-dom-protocol` references from `AGENTS.md` and `.agents/skills/webcompy-browser-development/SKILL.md`
- **THEN** the script exits with code 0 and reports zero dangling spec references

### Requirement: Spec changes shall trigger reference maintenance
When a spec is added, modified, or removed—including retiring `remote-dom-protocol` and `micropython-renderer`—the referencing universal docs (`openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `AGENTS.md`) SHALL be updated in the same change without transcribing mutable specification prose, keeping `AGENTS.md` at or below `24,000` UTF-8 bytes, and `scripts/check-doc-spec-refs.py` SHALL pass with zero findings. The `AGENTS.md` "Review Knowledge Maintenance" section SHALL enumerate this obligation.

#### Scenario: Spec removal leaves a dangling reference
- **WHEN** a spec is removed from `openspec/specs/` but a universal doc still references it
- **THEN** the checker SHALL fail on the dangling reference until the doc is updated

#### Scenario: Spec addition is referenced
- **WHEN** a new spec is added to `openspec/specs/`
- **THEN** the "Current Specs" list in `openspec/SPEC_INDEX.md` SHALL be updated with the new entry

#### Scenario: Hybrid runtime specs and invariants are indexed within universal doc guardrails
- **WHEN** `scripts/check-doc-spec-refs.py` runs after retiring `remote-dom-protocol` and `micropython-renderer` and updating `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`, `docs_app/documents/*.md`, and `docs_app/llms_preamble.md`
- **THEN** every `openspec/specs/<name>` path referenced across universal docs SHALL resolve to an active canonical spec (with zero references to retired `remote-dom-protocol` or `micropython-renderer`), zero retired API names SHALL appear, `AGENTS.md` SHALL remain `<= 24,000` UTF-8 bytes, all `.claude/` and `.opencode/` symlinks SHALL remain in 1-to-1 parity with `.agents/`, and the checker SHALL exit `0`
