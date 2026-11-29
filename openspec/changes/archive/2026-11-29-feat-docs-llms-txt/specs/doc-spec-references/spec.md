# Spec Delta

## MODIFIED Requirements

### Requirement: Checker script shall validate spec references and retired names

The stdlib-only checker (`scripts/check-doc-spec-refs.py`) SHALL scan universal docs (`AGENTS.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/*/SKILL.md`, `docs_app/documents/*.md`, and `docs_app/llms_preamble.md`) to verify every `openspec/specs/<name>` reference resolves and no retired API name appears. It SHALL exit non-zero when any violation is found.

#### Scenario: Dangling spec reference

- **WHEN** a universal doc references `openspec/specs/does-not-exist/spec.md`
- **THEN** the checker SHALL fail and list the missing spec path

#### Scenario: All references resolve and no retired names present

- **WHEN** every spec reference in the universal docs resolves and no retired API name remains
- **THEN** the checker SHALL exit success with no findings

#### Scenario: Retired API name or dangling spec reference in llms preamble

- **WHEN** `docs_app/llms_preamble.md` contains a retired API name or dangling `openspec/specs/` reference
- **THEN** `scripts/check-doc-spec-refs.py` SHALL report a violation naming `docs_app/llms_preamble.md` and exit non-zero
