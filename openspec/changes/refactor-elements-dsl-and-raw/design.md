# Design: Unify Lowercase HTML DSL in `webcompy.elements` and Isolate Dict-Based APIs in `webcompy.elements.raw`

## Context

See [proposal.md](proposal.md) for motivation. At `v0.0.21`, `webcompy.elements.html` implements both the 103 uppercase dict-based factories (`partial(create_element, ...)`, `TEXT`, `BR`) and the 102 lowercase `ElementFactory` instances (`_dsl.py`, `html_tags.py`, `__init__.pyi`), while `webcompy.html` re-exports that same catalog plus `slot` and `SlotEntry`. Meanwhile, `webcompy.elements` exposes `DOMEvent`, `DOMNode`, `DomNodeRef`, `BoundingClientRect`, boundary elements (`Suspense`, `ErrorBoundary`, `ClientOnly`, `Teleport`, `Transition`, `HeadElement`), control-flow generators (`switch`, `repeat`, `suspense`, `client_only`, `raw_html`, `text`), and dict-only helpers (`create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, `preserve_children_key`).

Static typing constraint: in `pyright`, creating `elements/__init__.pyi` shadows `elements/__init__.py` completely, which would force duplicating signatures for every non-HTML symbol on `webcompy.elements`. Keeping tag-specific factory stubs in a private helper module (`_tags.pyi`) avoids creating `elements/__init__.pyi`.

## Goals / Non-Goals

**Goals:**
- Consolidate all standard declarative element authoring symbols into `webcompy.elements` without introducing `elements/__init__.pyi`.
- Isolate all uppercase dict-based tag factories and dict-only construction helpers into a lazily loaded `webcompy.elements.raw` subpackage outside `webcompy.elements.__all__`.
- Eliminate duplicate `webcompy.html` and `webcompy.elements.html` modules immediately.
- Separate standard lowercase tags from `webcompy.elements.raw` exports in the API Reference generator.

**Non-Goals:**
- Adding compatibility shims, deprecation warnings, or pre-1.0 migration tables for `webcompy.html` or `webcompy.elements.html`.
- Adding `webcompy.html` or `webcompy.elements.html` to `RETIRED_PATTERNS` in `scripts/check-doc-spec-refs.py`.
- Altering runtime DOM rendering, hydration, `:bind`, `slot()`, or `reactive_view` execution semantics.

## Decisions

### 1. Consolidate into `webcompy.elements` instead of keeping `webcompy.html`
- **Choice**: Move lowercase DSL factories, `ElementFactory`, `slot`, and `SlotEntry` directly into `webcompy.elements`, and remove `webcompy.html` and `webcompy.elements.html`.
- **Alternative considered**: Keeping `webcompy.html` as a lowercase-only module while leaving `webcompy.elements` separate.
- **Rationale**: Everyday components import `DOMEvent`, `DomNodeRef`, `Teleport`, `Transition`, `Suspense`, `ErrorBoundary`, `ClientOnly`, `raw_html`, `text`, `switch`, and `repeat` alongside HTML tags. Keeping `webcompy.html` separate preserves split imports across two top-level namespaces for no architectural benefit. Zero symbol names collide between the current `webcompy.elements.__all__` (26 symbols) and the lowercase HTML tag catalog (105 names including `input`, `map`, `object`).

### 2. Name the low-level dict-based subpackage `webcompy.elements.raw` (not `legacy`)
- **Choice**: Move all 103 uppercase dict-based factories (`A`..`WBR`, `TEXT`, `BR`) plus `create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key` into `webcompy.elements.raw`, removing them from `webcompy.elements` top-level exports.
- **Alternative considered**: Naming the subpackage `webcompy.elements.legacy`, or leaving `create_element`, `event`, `noderef`, and `break_line` on `webcompy.elements`.
- **Rationale**: Dict-based APIs are not deprecated. They remain necessary for custom hyphenated or namespaced DOM events (e.g. `event("sl-change")`), dynamic attribute dictionaries in headless UI primitives, plugins, and schema-driven generators, and direct `Element` construction without DSL normalization or `_DslElementConfig` retention. Moving `create_element`, `event`, `noderef`, and `break_line` alongside `A`..`WBR` keeps the entire dict-based family in one cohesive subpackage and removes dict-only helpers from the primary `webcompy.elements` surface.

### 3. Localize `.pyi` stubs in `elements/_tags.pyi` and `elements/raw/__init__.pyi`
- **Choice**: Place lowercase factory instances in `elements/_tags.py` with tag-specific static overloads in `elements/_tags.pyi`, and re-export them from `elements/__init__.py`. Place uppercase factories and dict-based helpers in `elements/raw/` with `elements/raw/__init__.pyi`.
- **Alternative considered**: Creating `elements/__init__.pyi` covering all ~130 exports.
- **Rationale**: `elements/__init__.pyi` would shadow `elements/__init__.py` in `pyright` and require ongoing dual maintenance for `DOMEvent`, `Teleport`, `Suspense`, `repeat`, `switch`, `types`, `typealias`, and other non-tag APIs. Isolating tag stubs in `_tags.pyi` keeps full tag-specific typing (`_InputFactory`, `_ButtonFactory`, `_AFactory`, etc.) while letting `pyright` infer all other `elements` symbols directly from source.

### 4. Target module layout

```text
packages/webcompy/src/webcompy/
  __init__.py                 # Remove "html" from TYPE_CHECKING, _SUBMODULES, __all__
  elements/
    __init__.py               # Re-export lowercase tags + DSL core + DOM types + boundary elements
                              # + repeat/switch/suspense/client_only/raw_html/text + types/typealias.
                              # PEP 562 __getattr__ + TYPE_CHECKING guard for lazy `raw` (not in __all__).
    _dsl.py                   # Moved from elements/html/_dsl.py
    _tags.py                  # 102 lowercase ElementFactory constants + input/map/object aliases
    _tags.pyi                 # Tag-specific static type stubs (_InputFactory, _ButtonFactory, ...)
    generators.py             # repeat, switch, suspense, client_only, text, raw_html, SwitchCase, NodeGenerator
    raw/
      __init__.py             # Exports A..WBR, TEXT, BR, create_element, event, noderef, break_line, key types
      __init__.pyi            # Typed stubs for uppercase factories, TEXT, BR, and low-level helpers
      _factory.py             # create_element, event, noderef, break_line, EventKey, DomNodeRefKey,
                              # PreserveChildrenKey, preserve_children_key
      _tags.py                # 103 uppercase factories (partial(create_element, ...), TEXT, BR)
    types/                    # Unchanged structure; update internal _dsl import paths
    typealias/                # Unchanged
  html/                       # DELETED
  elements/html/              # DELETED
```

### 5. Lazy `raw` access without eager import or `__all__` pollution
- **Choice**: In `elements/__init__.py`, declare `raw` inside `if TYPE_CHECKING:` and resolve `"raw"` in `__getattr__` via `importlib.import_module(".raw", __name__)` (caching into `globals()`), while omitting `"raw"` from `elements.__all__`.
- **Rationale**: Standard views avoid importing and allocating 103 `partial(create_element, ...)` objects during startup, `elements.__all__` and primary completion stay focused on the declarative API, and `from webcompy.elements.raw import ...`, `from webcompy.elements import raw`, and `elements.raw` all resolve to the identical module object.

### 6. Immediate removal without compatibility shims or retired-pattern blocklist
- **Choice**: Delete `webcompy.html` and `webcompy.elements.html` directly, rewrite `docs_app/documents/programmatic_elements.md` directly around `webcompy.elements.raw` (removing the old backward-compatibility table), and leave `scripts/check-doc-spec-refs.py` unchanged.
- **Rationale**: WebComPy is pre-1.0 (`0.0.x`). Keeping parallel shims, migration guides, or artificial `RETIRED_PATTERNS` entries adds noise without user value.

### 7. API Reference generator separation
- **Choice**: Update `scripts/generate_api_reference.py` so `api_core_elements_routing.md` puts `webcompy.elements._tags` lowercase factories in `HTML Tag Factories` and places `webcompy.elements.raw` exports (uppercase factories, `TEXT`, `BR`, `create_element`, `event`, `noderef`, `break_line`) in a separate `Raw / Low-Level Element Factories` section, validating `__all__` completeness for `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view`.
- **Rationale**: Eliminates the interleaved `A`/`a` table while preserving full reference coverage of both standard and raw surfaces.

## Risks / Trade-offs

- **[Wide import churn across internal modules, tests, E2E, demos, and docs]** -> Mitigation: Perform mechanical relocation in staged tasks (core/testing -> CLI templates & blueprints -> tests/E2E -> docs/demos/READMEs/skills -> API Reference/LLMs/indexes), verifying `pyright`, `ruff`, `pytest`, and `webcompy generate` at each stage.
- **[`elements._tags.pyi` re-export resolution in `pyright`]** -> Mitigation: Verify both positive/negative DSL typing fixtures and `from webcompy.elements.raw import TEXT` zero-warning checks in `tests/acceptance/html_dsl/test_type_stubs.py` immediately after relocating the modules.
- **[`elements/__init__.py` `__dir__` / `__getattr__` interaction with `scripts/_api_surface.py`]** -> Mitigation: Verify `scripts/_api_surface.py` resolves all symbols in `webcompy.elements.__all__`, `webcompy.elements.raw.__all__`, and `webcompy.reactive_view.__all__` with zero unresolved exports via `python3 scripts/generate_api_reference.py --check`.
- **[Circular imports between `elements/__init__.py`, `elements/_dsl.py`, `elements/_tags.py`, `elements/types/`, and `elements/raw/`]** -> Mitigation: Keep `elements/raw/_factory.py` independent of `_dsl.py` and `_tags.py`, and retain lazy function-local imports for `_dsl` inside `elements/types/_element.py`, `elements/types/_base.py`, `components/_component.py`, and `router/_link.py`.
- **[Protected test updates in `tests/acceptance/` and `tests/invariants/`]** -> Mitigation: Update specs first (this proposal); adjust acceptance/invariant assertions strictly to match the updated spec contracts without weakening checks.
- **[No `elements/__init__.py` conflict with `input`/`map`/`object`]** -> Mitigation: Keep `input`, `map`, and `object` outside `elements.__all__` exactly as specified in `REQ-HTMLDSL-001` so wildcard imports do not shadow Python builtins.
