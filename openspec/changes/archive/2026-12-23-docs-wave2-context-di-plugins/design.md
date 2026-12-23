# Design Notes: Wave 2 (Batch 2B): Consolidate RenderContext & DI Specs and Refresh Plugin System

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `render-context-abc` into `render-context` (`REQ-CTX-*`) and retire `render-context-abc`.
- Merge `di-scope` into `di-injection` (`REQ-DI-*`) and retire `di-scope` (updating `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `.agents/skills/webcompy-browser-development/SKILL.md:39`).
- Extract permanent ContextVar + module-level fallback rules (`_active_consumer`, `_in_notification_phase`, 3-ContextVar unwind walk) into `render-context-invariants` (`INV-CTX-*`) so behavioral specs remain free of private `_symbol` leaks while preserving those invariants.
- Tag `plugin-script` as both `api` (public `PluginScript` dataclass exported from `webcompy.app`) and `contract` (pre-paint `<head>` scheduling).
