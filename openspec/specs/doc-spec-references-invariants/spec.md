# doc-spec-references-invariants Specification

## Purpose

Permanent documentation-reference invariants: the specification tree is the single source of truth, universal docs reference owning specifications instead of transcribing them, a standard-library-only checker keeps references and the retired-name blocklist clean, agent instructions stay within size limits, and harness symlink mirrors stay in parity with the single source tree.

## Requirements

### Requirement: Universal docs reference specs instead of transcribing detail [INV-DOCREF-001]

- **Boundary**: `contract`
- **Scope**: `AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/*/SKILL.md`

The specification tree SHALL be the single source of truth for requirements and API naming. Universal docs SHALL NOT transcribe mutable specification prose or API enumerations and SHALL reference the owning specification by path.

#### Scenario: [Contract] Invariants are referenced by heading and path

- **WHEN** a universal doc conveys a framework invariant
- **THEN** the doc SHALL present a heading plus the owning specification path without restating requirement prose

#### Scenario: [Contract] Reactive primitives are referenced, not enumerated

- **WHEN** a universal doc mentions reactive state primitives
- **THEN** the doc SHALL point to the reactive and composables specifications instead of enumerating class names

### Requirement: Retired API names never reappear in universal docs [INV-DOCREF-002]

- **Boundary**: `contract`
- **Scope**: `scripts/check-doc-spec-refs.py` (`RETIRED_API_NAMES`, `RETIRED_PATTERNS`)

Retired reactive-family names, the retired reactive module path, retired legacy-runtime transport and worker symbols, and retired styling/scoping API names (including legacy CID attributes and scope markers) SHALL NOT appear in universal docs. Current signal-family and `webcompy.css` names SHALL be used instead. When a public API is renamed, the retired name SHALL be added to the checker blocklist.

#### Scenario: [Contract] Stale retired name fails validation

- **WHEN** a universal doc contains a retired reactive alias or module path
- **THEN** the checker SHALL report an error

### Requirement: Checker validates spec references and retired names [INV-DOCREF-003]

- **Boundary**: `contract`
- **Scope**: `scripts/check-doc-spec-refs.py`

The standard-library-only checker SHALL scan agent instructions, contributing guides, readme files, the specification index, skill files, documentation documents, and the LLM preamble. Every specification path reference SHALL resolve to an existing specification and no retired API name SHALL appear. The checker SHALL exit non-zero on any violation.

#### Scenario: [Contract] Dangling specification reference fails

- **WHEN** a universal doc references a nonexistent specification path
- **THEN** the checker SHALL fail and list the missing path

#### Scenario: [Contract] Retired spec reference fails validation

- **WHEN** a universal doc references a retired legacy-runtime specification
- **THEN** the checker SHALL exit non-zero and report the dangling reference

#### Scenario: [Contract] Clean references pass

- **WHEN** every specification reference resolves and no retired name remains
- **THEN** the checker SHALL exit success with no findings

### Requirement: Spec changes trigger reference maintenance [INV-DOCREF-004]

- **Boundary**: `contract`
- **Scope**: `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`

When a specification is added, modified, or removed, referencing universal docs SHALL be updated in the same change without transcribing mutable prose. The specification index Current Specs list SHALL gain new entries. The checker SHALL pass with zero findings after maintenance.

#### Scenario: [Contract] Removal without doc update fails

- **WHEN** a specification is removed while a universal doc still references it
- **THEN** the checker SHALL fail until the doc is updated

#### Scenario: [Contract] Addition is indexed

- **WHEN** a new specification is added
- **THEN** the specification index Current Specs list SHALL be updated with the new entry

### Requirement: Agent instructions stay within size limits [INV-DOCREF-005]

- **Boundary**: `contract`
- **Scope**: `AGENTS.md` (24,000-byte cap), `openspec/SPEC_INDEX.md` (navigation indexes)

Agent instructions SHALL NOT exceed 24,000 UTF-8 bytes so loaders with per-file caps ingest the full file. Mutable navigation indexes SHALL live in the specification index, and the checker SHALL enforce the byte limit.

#### Scenario: [Contract] Oversized instructions fail validation

- **WHEN** agent instructions exceed 24,000 bytes
- **THEN** the checker SHALL report a violation and exit non-zero

### Requirement: Harness symlink mirrors stay in parity [INV-DOCREF-006]

- **Boundary**: `contract`
- **Scope**: `CLAUDE.md`, `.claude/skills/`, `.claude/commands/`, `.opencode/commands/`, `.agents/skills/`, `.agents/commands/`

The Claude instructions file SHALL be a relative symlink to the agent instructions file. Each mirror directory SHALL be a physical directory whose entries are non-dangling relative symlinks matching the source tree one-to-one. The checker SHALL verify targets, directory types, and parity.

#### Scenario: [Contract] Mirror mismatch fails validation

- **WHEN** a skill or command lacks a matching mirror symlink or an extra entry exists
- **THEN** the checker SHALL report the mismatch and exit non-zero

#### Scenario: [Contract] Broken mirror structure fails validation

- **WHEN** a mirror directory is itself a symlink or any target is broken
- **THEN** the checker SHALL report the error and exit non-zero

#### Scenario: [Contract] Full parity passes validation

- **WHEN** all mirror symlinks match the source tree one-to-one
- **THEN** the parity check SHALL pass
