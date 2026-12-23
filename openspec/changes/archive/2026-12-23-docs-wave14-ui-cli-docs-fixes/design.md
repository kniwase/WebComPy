# Design: UI, CLI, Docs, Demo, and Harness Spec Remediation (PR 14-5)

## Key Decisions

1. **Retirement of `reactive-dropdown` & `reactive-dropdown-testing`**: `aria-haspopup="true"` custom navbar dropdown code and `TEST-RDROP-*` tests do not exist anywhere in `v0.0.20`; `docs_app/components/navigation.py` uses first-party `webcompy.ui.Dropdown` governed by `ui-overlay`. Both specs are retired with `retire_capabilities: true` and `RDROP` is removed from `SPEC_INDEX.md` at Stage 3 sync.
2. **Requirement-Level Check 9 Allowlist Usage**: `REQ-DOCSSITE-045` and `REQ-BDUALRUN-002` document the literal `PyScript` strings currently rendered/emitted by unedited `docs_app/templates/home.py` and `webcompy_cli/_browser_probes.py` (`LEGACY_REQ_ALLOWLIST` in `scripts/audit_specs.py`), with follow-up code-cleanup candidates recorded in `.tmp/discovered-bugs.md`.
3. **`project-local-cache` vs `cli` / `package-kind` vs `dependency-resolver`**: Existing `REQ-CACHE-*` and `REQ-PKGKIND-*` IDs are retained intact to preserve requirement ID stability while clarifying scope boundaries.
