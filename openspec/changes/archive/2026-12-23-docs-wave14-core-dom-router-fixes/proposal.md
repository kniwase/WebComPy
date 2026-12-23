# Proposal: Wave 14: Remediate Core, DOM, State, and Router Specs (P0 + P1)

- **Change ID**: `docs-wave14-core-dom-router-fixes`
- **Wave / PR**: `wave-14` (PR 14-3)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Holistic verification of the Core, Ports, Reactivity, Elements, Template, Async Rendering, and Router specifications against `v0.0.20` source code found:
1. **Direct factual contradictions (P0)**:
   - `REQ-CONFIG-022` claims `WebComPyApp.__init__` provides ports before root construction (contradicts `_app.py` and `REQ-CTX-004`).
   - `REQ-CONFIG-023` & `REQ-COMPOSABLE-014` claim `Theme.DARK` sets `data-theme="dark"` on `<html>` (contradicts `ui/theme/_manager.py` and `theme-system/spec.md`).
   - `REQ-SCOPEDCSS-014` & `REQ-LIFECYCLE-007` claim `scoped_styles` is sorted by component id (contradicts `_root_component.py:294` and `REQ-COMP-009`, which sort by component name).
   - `REQ-ASYNC-002` & `REQ-BAPI-004` claim `HttpClient` rejects server requests and `form_data` uses raw `browser.fetch` + `to_js_object` (`ajax/_fetch.py` routes JSON/`body_data`/`form_data` through `FETCH_PORT_KEY` and restricts raw `browser.fetch` to `form_element` using `FFI_PORT_KEY.to_js`).
   - `REQ-PORT-012` claims `DOMEvent` is importable from `webcompy.ports` (`ImportError` in `ports/__init__.py`); `TransitionPort` and `MediaQueryPort` (`webcompy.ports.__all__`) have zero requirements.
   - `REQ-BAPI-009` claims `browser.js` is immediately available (`_raw.py` exposes `pyodide` and private `_js` only); `REQ-BAPI-010/011`, `REQ-CLIENTONLY-003/004`, `REQ-CTX-010` retain deleted `live-client worker` prose.
   - `REQ-CTX-006` claims `create_test_app` remains importable from `webcompy.testing` (empty 0-byte shim; canonical is `webcompy_testing`).
   - `REQ-ELEM-006` & `REQ-LIST-006` claim 1-arg `repeat(dict, lambda v: ...)` and 2-arg list index templates work (`_repeat.py:106-123` raises `TypeError`; `generators.py` overload bug logged separately).
   - `REQ-APP-006` writes `*[hidden]{display:none}` instead of `*[hidden]{display: none;}` (`_head.py:307`); `REQ-VDOM-012` implies `get_element_by_id` works when attached; `REQ-LIFECYCLE-010` tests removed `"unnamed components"`; `REQ-TELEPORT-007/011` mention `py` script elements; `REQ-EFFECT-003` & `REQ-ASETUP-005` & `REQ-COMPOSABLE-022` & `router` reference unexported symbols as public imports; `REQ-ROSIG-003/004`, `REQ-SIGSTR-003/004`, `REQ-RESPORT-008`, `REQ-CONFIG-004`, `REQ-CONFIG-014`, `REQ-ROUTER-032` have signature/config/prose inaccuracies.
2. **Stale `## Purpose` headers (10 specs)** and **misplaced/historical requirements** (`REQ-ASYNCR-017` moved to `INV-TESTPATH-010`, `REQ-ASYNCR-016` orphaned SSG scenario, `REQ-ROUTER-019/021/022`, `REQ-REACT-010/013` duplicating `INV-REACT-001` with private class names, `REQ-PORT-002` `__del__` detail).
3. **Unintended detail loss vs. `main` (P1)** and **verbatim cross-spec duplication**: `REQ-TMPL-013` lost the 16 built-in filters, `REQ-TMPL-062` lost the 6 HTML5 boundary tags and bind-time allocation avoidance, `REQ-ELEM-042` lost `ref.element` / `get_bounding_client_rect()` / `BoundingClientRect` names; `REQ-APP-010..012` duplicate `REQ-CONFIG-006/007/009`, `REQ-COMPOSABLE-012` duplicates `REQ-ROUTER-023`, and `REQ-PROJCFG-005` duplicates `REQ-CONFIG-001/004`.

## What Changes

- Refresh `## Purpose` sections directly in `app-config`, `async`, `async-component-setup`, `port-provisioning`, `project-config`, `reactive`, `render-context`, `suspense`, `template-engine`, and `virtual-dom`.
- Author delta specs for the Core / Ports / Reactivity / Elements / Template / Async Rendering / Router capabilities (plus paired `-testing` deltas where requirements are added or retired, preserving IDs with gaps for retired IDs and adding `REQ-PORT-038`/`039` + `TEST-PORT-038`/`039`).
- Retire duplicate/historical requirements (`REQ-APP-010..012`, `REQ-PROJCFG-005`, `REQ-COMPOSABLE-012`, `REQ-ASYNCR-017`, `REQ-ROUTER-019/021/022`, `REQ-REACT-010/013`) along with their paired `TEST-*` requirements (none of which are referenced by `tests/acceptance/`).

## Known Issues Addressed

- Documents verified `v0.0.20` behavior for `_repeat.py` vs `generators.py` overloads (`repeat` runtime `TypeError` logged in `.tmp/discovered-bugs.md`, no code edits).

## Non-goals

- No production or `docs_app/` code changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty).
- Bulk refresh of bare `Boundary-Classes` in existing `-testing` specs is handled in PR 14-7 and PR 14-8 (only newly added `TEST-PORT-038/039` carry concrete `Boundary-Classes` here).
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-core-dom-router-fixes --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-core-dom-router-fixes/specs --strict --only <touched-caps> --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` with 0 issues (plus Check 11 verified clean on newly added `TEST-PORT-038/039`).
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check_protected_tests.py --trace`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, and `uv run pyright` pass.
