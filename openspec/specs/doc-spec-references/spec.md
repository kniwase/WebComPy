# Doc Spec References

## Purpose

`openspec/specs/` is the single source of truth for WebComPy requirements and API naming. The universal documentation files (`AGENTS.md`, `CONTRIBUTING.*`, `openspec/SPEC_INDEX.md`, `.agents/skills/*/SKILL.md`) are expected to be stable and general, but they historically transcribed mutable spec content — causing drift when the specs changed (e.g. the `Reactive` → `Signal` rename left stale references in live docs). This capability governs how universal docs refer to specs, enforces `AGENTS.md` size limits for cross-harness compatibility and SSOT symlink parity, and provides a machine-checkable guardrail so retired API names and dangling spec references are caught before they merge.

## Requirements

### Requirement: Universal docs shall reference specs instead of transcribing spec detail

`openspec/specs/` SHALL be the single source of truth for WebComPy requirements and API naming. Universal docs (`AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `openspec/SPEC_INDEX.md`, and `.agents/skills/*/SKILL.md`) SHALL NOT transcribe mutable specification prose or API enumerations, and SHALL reference the owning spec by path (e.g. `openspec/specs/reactive/spec.md`).

#### Scenario: Framework invariants are referenced, not transcribed

- **WHEN** a universal doc needs to convey a framework invariant (e.g. reactive contracts, error handling, hydration rules)
- **THEN** the doc SHALL present the invariant as a heading plus a reference to the owning spec file, and SHALL NOT restate the full requirement prose

#### Scenario: Reactive primitive names are referenced, not enumerated

- **WHEN** a universal doc's code-conventions section mentions reactive state primitives
- **THEN** the doc SHALL point to `openspec/specs/reactive/spec.md` (and `openspec/specs/composables/spec.md` as applicable) instead of enumerating mutable class names such as the retired `Reactive` alias

### Requirement: Retired API names shall not reappear in universal docs

The retired `Reactive`-family API names (`webcompy.reactive`, `ReactiveBase`, `Reactive(...)`, `Reactive[...]`, `ReactiveNode`, `ReactiveEdge`, `ReactiveReceivable`, `ReadonlyReactive`, `__reactive_members__`) SHALL NOT appear in the universal documentation files. The current names (`Signal`, `SignalBase`, `SignalNode`, `SignalEdge`, `SignalReceivable`, `ReadonlySignal`) SHALL be used instead.

#### Scenario: Stale Reactive reference in a skill file

- **WHEN** any universal doc contains `Reactive(0)`, `Reactive[T]`, `ReactiveBase`, or `webcompy.reactive`
- **THEN** the checker script SHALL report an error

#### Scenario: Rename introduces a new retired name

- **WHEN** a future change renames a public API
- **THEN** the old name SHALL be added to the checker's blocklist so docs referencing it fail validation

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

### Requirement: AGENTS.md shall stay within cross-harness rule size limits

`AGENTS.md` UTF-8 byte size SHALL NOT exceed 24,000 bytes so rule loaders with per-file caps (such as Antigravity) ingest the entire file without truncation. Mutable spec navigation indexes (`Framework Invariants`, `File → Spec Mapping`, `Current Specs`) SHALL live in `openspec/SPEC_INDEX.md`, and `scripts/check-doc-spec-refs.py` SHALL enforce the byte limit.

#### Scenario: AGENTS.md exceeds 24,000 bytes

- **WHEN** `AGENTS.md` exceeds 24,000 UTF-8 bytes
- **THEN** `scripts/check-doc-spec-refs.py` SHALL report a violation and exit non-zero

#### Scenario: AGENTS.md within size cap

- **WHEN** `AGENTS.md` is at or below 24,000 UTF-8 bytes
- **THEN** the byte-cap check in `scripts/check-doc-spec-refs.py` SHALL pass

### Requirement: Harness skill and command symlink mirrors shall stay in parity with SSOT

`CLAUDE.md` SHALL be a relative symlink to `AGENTS.md`. `.claude/skills/`, `.claude/commands/`, and `.opencode/commands/` SHALL be physical directories whose entries are non-dangling relative symlinks matching `.agents/skills/` and `.agents/commands/` 1-to-1. `scripts/check-doc-spec-refs.py` SHALL verify symlink targets, directory types, and parity.

#### Scenario: Missing or extra symlink in mirror directory

- **WHEN** a skill or command exists in `.agents/` without a matching relative symlink in its mirror directory (or an extra entry exists in the mirror)
- **THEN** `scripts/check-doc-spec-refs.py` SHALL report the mismatch and exit non-zero

#### Scenario: Parent mirror directory is itself a symlink or entry is broken

- **WHEN** `CLAUDE.md` is not a valid relative symlink to `AGENTS.md`, a mirror directory itself is a symlink, or any symlink target is broken or does not resolve to the SSOT entry
- **THEN** `scripts/check-doc-spec-refs.py` SHALL report the error and exit non-zero

#### Scenario: All mirror symlinks match SSOT

- **WHEN** `CLAUDE.md` links to `AGENTS.md` and all three mirror directories are physical directories whose entries match `.agents/` 1-to-1 via valid relative symlinks
- **THEN** the mirror parity check in `scripts/check-doc-spec-refs.py` SHALL pass
