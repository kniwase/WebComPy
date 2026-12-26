# Proposal: Unify Lowercase HTML DSL in `webcompy.elements` and Isolate Dict-Based APIs in `webcompy.elements.raw`

## Why

Currently, both `webcompy.html` and `webcompy.elements.html` duplicate roughly 205 mixed uppercase and lowercase tag factories (placing 103 uppercase dict-based factories ahead of lowercase factories in ASCII autocomplete and interleaving `A`/`a` in the API Reference), while `webcompy.elements` separately holds `DOMEvent`, `DomNodeRef`, `Teleport`, `Transition`, `Suspense`, `ErrorBoundary`, `ClientOnly`, `raw_html`, `text`, `slot`, `switch`, and `repeat` alongside dict-only helpers (`create_element`, `event`, `noderef`, `break_line`) and the `html` submodule. Consolidating standard declarative elements into `webcompy.elements` and isolating direct dict-based primitives and uppercase factories into a lazily loaded `webcompy.elements.raw` subpackage eliminates split imports and removes clutter from the primary namespace while keeping a dedicated home for legitimate low-level use cases.

## What Changes

- **Consolidate standard declarative element DSL into `webcompy.elements`**
  - **BREAKING**: Move the 102 lowercase HTML tag DSL factories (`a`..`wbr`, with `del_`, `input_`, `map_`, and `object_` in `__all__` and builtin-colliding `input`, `map`, and `object` retained as module attributes outside `__all__`), plus `ElementFactory`, `slot`, and `SlotEntry`, directly into `webcompy.elements`.
  - Localize lowercase factory implementations and tag-specific static type stubs under `webcompy.elements` internal modules so `webcompy.elements` requires no `__init__.pyi` override for existing DOM types, boundary components, and control-flow helpers.
- **Create lazy low-level subpackage `webcompy.elements.raw`**
  - **BREAKING**: Move all 103 uppercase dict-based tag factories (`A`..`WBR`, `TEXT`, `BR`) and the dict-based low-level primitives (`create_element`, `event`, `noderef`, `break_line`, along with `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key`) completely out of `webcompy.elements` into `webcompy.elements.raw`.
  - Keep `webcompy.elements.raw` unimported when `webcompy.elements` loads and omit `"raw"` from `webcompy.elements.__all__`, while supporting on-demand lazy resolution via `from webcompy.elements.raw import ...`, `from webcompy.elements import raw`, and `elements.raw`.
  - Position `webcompy.elements.raw` as the direct dict-based low-level element construction layer for custom hyphenated or namespaced DOM events (for example, `event("sl-change")`), dynamic attribute dictionaries in headless UI primitives, plugins, or schema-driven builders, and direct `Element` creation without DSL normalization or retained configuration.
- **Remove duplicate `html` modules immediately (no compatibility shims)**
  - **BREAKING**: Delete `packages/webcompy/src/webcompy/html/`, `packages/webcompy/src/webcompy/elements/html/`, and the `"html"` submodule entry from `packages/webcompy/src/webcompy/__init__.py`.
- **Align internal packages, templates, docs, tooling, and tests**
  - Update internal packages (`ui/headless/`, `ui/code_block/`, `app/_root_component.py`, `components/`, `reactive_view/`, `router/`, `elements/types/`, `webcompy_testing`, `webcompy_cli/template_data/`), reference deployment `templates/`, `docs_app/` (UI, all 22 live demos, guides, rewriting `programmatic_elements.md` directly around `webcompy.elements.raw` with no backward-compatibility table, API Reference generator, `llms_preamble.md`, and search index), READMEs, agent skills, and unit/acceptance/E2E test suites.

## Behavior Boundaries Affected

- `end-user`: Views authored via `webcompy.elements` lowercase tag factories and reactive control flow render and hydrate identically in Direct Pyodide and CPython SSR/SSG; documentation pages, live demos, and scaffolded apps consistently present `webcompy.elements` and `webcompy.elements.raw`.
- `api`: Lowercase HTML tag factories move from `webcompy.html` / `webcompy.elements.html` to `webcompy.elements`; uppercase factories plus `create_element`, `event`, `noderef`, and `break_line` move to lazy `webcompy.elements.raw` (excluded from `webcompy.elements.__all__`); `webcompy.html` and `webcompy.elements.html` are removed; `webcompy init` emits `webcompy.elements` imports; API reference generation and `llms*.txt` bundles reflect the unified module layout.
- `contract`: Static type stubs cover `webcompy.elements` lowercase tag factories and `webcompy.elements.raw` uppercase/low-level exports with zero unknown-import-symbol warnings; `webcompy.elements.raw` resolves identically across import orders without eager loading; API Reference generator checks `__all__` completeness for `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view`.

## Known Issues Addressed

- Eliminates split imports between `webcompy.html` and `webcompy.elements` for everyday component authoring (`DOMEvent`, `DomNodeRef`, `Teleport`, `Transition`, `Suspense`, `ErrorBoundary`, `ClientOnly`, `raw_html`, `text`, `slot`).
- Removes duplicate `webcompy.html` and `webcompy.elements.html` modules that exposed identical mixed uppercase/lowercase catalogs.
- Prevents 103 uppercase dict-based factories and dict-only helpers from cluttering primary IDE autocomplete, `webcompy.elements.__all__`, and the standard `HTML Tag Factories` table in the API Reference.

## Non-goals

- Deprecating or removing uppercase dict-based factories or `create_element`, `event`, `noderef`, and `break_line` — they remain supported first-class low-level APIs in `webcompy.elements.raw`.
- Providing compatibility shims, deprecation warnings, migration guides, or backward-compatibility rewrite tables for removed pre-1.0 paths (`webcompy.html` and `webcompy.elements.html`).
- Adding `webcompy.html` or `webcompy.elements.html` to `RETIRED_PATTERNS` in `scripts/check-doc-spec-refs.py`.
- Changing runtime semantics of `ElementFactory`, `slot()`, `reactive_view`, `:bind`, or DOM rendering and hydration.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `html-dsl`: Move lowercase HTML tag DSL factories, `slot`, `SlotEntry`, and `ElementFactory` into `webcompy.elements`, update raw-element references to `webcompy.elements.raw`, update static type stub contracts, and remove `webcompy.html` and `webcompy.elements.html`.
- `html-dsl-testing`: Trace updated `REQ-HTMLDSL-*` module layout, stub verification, and absence of `webcompy.html` / `webcompy.elements.html`.
- `elements`: Add `webcompy.elements.raw` contract (`REQ-ELEM-048`) covering uppercase tag factories, `create_element`, `event`, `noderef`, `break_line`, lazy loading, and exclusion from `webcompy.elements` top-level and `__all__`; update `REQ-ELEM-003` example notation.
- `elements-testing`: Add `TEST-ELEM-048` verifying `webcompy.elements.raw` exports, catalog parity, lazy loading, module identity, and absence from `webcompy.elements` top-level and `__all__`.
- `reactive-view`: Update `REQ-RVIEW-010` non-re-export constraint from `webcompy.html` to `webcompy.elements`.
- `reactive-view-testing`: Update `TEST-RVIEW-010` to assert `webcompy.elements` does not expose `reactive_view`.
- `cli`: Update `REQ-CLI-052` so `webcompy init` generates `webcompy.elements` lowercase tag imports with zero `webcompy.elements.raw` uppercase calls.
- `cli-testing`: Update `TEST-CLI-052` AST verification to assert `webcompy.elements` imports and zero `webcompy.elements.raw` uppercase calls.
- `docs-site-documents`: Update `REQ-DOCSSITE-049`, `REQ-DOCSSITE-051`, and `REQ-DOCSSITE-052` to standardize guides, demos, blueprints, home showcase, docstrings, and READMEs on `webcompy.elements`, documenting `webcompy.elements.raw` directly in `/documents/advanced/programmatic-elements` without a backward-compatibility table.
- `docs-api-reference`: Update `REQ-DOCSAPI-004` to cover `__all__` completeness for `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view` with separated standard and raw tag factory sections.
- `docs-llms-txt`: Update `REQ-DOCSLLMS-008` so `llms*.txt` bundles present canonical `webcompy.elements` and `webcompy.reactive_view` usage within character budgets.

## Impact

- **Core & workspace packages**: `packages/webcompy/src/webcompy/` (`__init__.py`, `elements/`, `html/` deleted, `app/_root_component.py`, `components/`, `reactive_view/`, `router/`, `ui/headless/`, `ui/code_block/`), `packages/webcompy-testing/`, `packages/webcompy-cli/src/webcompy_cli/template_data/`.
- **Templates & docs**: `templates/`, `docs_app/` (`documents/`, `static/_demos/`, `pages/`, `components/`, `layout/`, `templates/`, `llms_preamble.md`, `docs_search_index.py`), `README.md`, `README.ja.md`, `packages/webcompy/README.md`, `.agents/skills/*/SKILL.md`.
- **Tooling & specs**: `scripts/generate_api_reference.py`, `openspec/SPEC_INDEX.md`, and the 11 capabilities listed above (`scripts/check-doc-spec-refs.py` remains unchanged).
- **Tests**: Unit, acceptance, invariant, and E2E suites across `tests/` and `e2e/`.
