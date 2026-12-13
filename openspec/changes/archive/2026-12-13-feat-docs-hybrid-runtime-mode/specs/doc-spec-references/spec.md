# Spec Delta

## MODIFIED Requirements

### Requirement: Spec changes shall trigger reference maintenance

When a spec is added, modified, or removed—including the hybrid runtime capability specs (`remote-dom-protocol` and `micropython-renderer`) and extended port/worker/runtime specs—the referencing universal docs (`openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `AGENTS.md`) SHALL be updated in the same change without transcribing mutable specification prose, keeping `AGENTS.md` at or below `24,000` UTF-8 bytes, and `scripts/check-doc-spec-refs.py` SHALL pass with zero findings. The `AGENTS.md` "Review Knowledge Maintenance" section SHALL enumerate this obligation.

#### Scenario: Hybrid runtime specs and invariants are indexed within universal doc guardrails
- **WHEN** `scripts/check-doc-spec-refs.py` runs after updating `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `AGENTS.md`, `docs_app/documents/*.md`, and `docs_app/llms_preamble.md`
- **THEN** every `openspec/specs/<name>` path referenced across universal docs SHALL resolve (including `remote-dom-protocol` and `micropython-renderer`), zero retired API names SHALL appear, `AGENTS.md` SHALL remain `<= 24,000` UTF-8 bytes, all `.claude/` and `.opencode/` symlinks SHALL remain in 1-to-1 parity with `.agents/`, and the checker SHALL exit `0`
