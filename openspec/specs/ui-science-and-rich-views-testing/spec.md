# ui-science-and-rich-views-testing Specification

## Purpose

Verification specification for `ui-science-and-rich-views`: maps `REQ-UISCI-001` through `REQ-UISCI-008` 1-to-1 to deterministic tier-1 tests covering `Figure`, `Math` (MathML Core + `MathRenderer` DI), pre-sanitized reactive `ui.Markdown`, `JsonViewer`, `StatusBox`, and three-namespace export parity.

## Requirements

### Requirement: Figure Blob URL and download verification [TEST-UISCI-001]

- **Traces**: `REQ-UISCI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; static/`Signal[bytes]`, Blob URL revocation, SVG `<img>`+`alt`, SSR `noop`, zoom `Modal`, PNG/SVG `FakeDownloadPort`
- **Pass-Criteria**: SHALL hold: SVG uses `<img alt="...">` (zero inline `<svg>`); replaced URLs revoke via macro-task, unmount synchronously; SSR omits `src="None"`; zoom opens; downloads record explicit MIME types.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Figure` renders static/signal PNG and SVG bytes with `alt`, updates, unmounts, renders in SSR, opens zoom, and downloads via `FakeDownloadPort`
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: Math MathML Core compilation and escaping verification [TEST-UISCI-002]

- **Traces**: `REQ-UISCI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; MathML tokens/matrices/delimiters, `<script>`/`href`/`on*`/dangerous schemes escaping, deep nesting, malformed syntax
- **Pass-Criteria**: SHALL hold: valid LaTeX produces `<math display="...">` MathML Core; adversarial, deeply nested, and malformed inputs emit escaped text with zero raw HTML or dangerous schemes.

#### Scenario: Traced requirement 002 holds

- **WHEN** `Math` compiles valid scientific expressions, deeply nested braces, malformed LaTeX, and XSS payloads
- **THEN** MathML structure, recursion fallback, and strict escaping SHALL match the pass criteria

### Requirement: MathRenderer DI override verification [TEST-UISCI-003]

- **Traces**: `REQ-UISCI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy `webcompy.ui.math` import, `MATH_RENDERER_KEY` (`InjectKey[MathRenderer]`) default vs overridden `webcompy.elements.types.ElementAbstract`
- **Pass-Criteria**: SHALL hold: importing `webcompy.ui` does not eagerly load `webcompy.ui.math`; providing a custom `MathRenderer` via `InjectKey` invokes `render(latex, display=...)` and mounts its returned `ElementAbstract`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `webcompy.ui` imports in a fresh interpreter and `Math` renders with and without a DI `MATH_RENDERER_KEY` override
- **THEN** lazy loading, fallback MathML rendering, and custom `ElementAbstract` rendering SHALL hold

### Requirement: Reactive pre-sanitized ui.Markdown verification [TEST-UISCI-004]

- **Traces**: `REQ-UISCI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `str`/`Signal`/`Computed`, `REJECTED_TAGS`, `on*`, normalized dangerous schemes, `{{ }}`/`{% %}`/hyphenated tags, malformed HTML, code spans
- **Pass-Criteria**: SHALL render reactively without `WebComPyException`, neutralize unsafe tags/attrs/obfuscated schemes/templates outside code, and keep literal code `<script>`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `ui.Markdown` mutates across headings, all `REJECTED_TAGS`, `img`/`a` dangerous and obfuscated schemes (`JaVaScRiPt:`, `java\tscript:`), `on*` attrs, template syntax, malformed HTML, and code-span `<script>`
- **THEN** reactive updates, sanitization, zero exceptions, and code literal preservation SHALL hold

### Requirement: JsonViewer collapsible tree verification [TEST-UISCI-005]

- **Traces**: `REQ-UISCI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `expand_depth`, node toggle, HTML text escaping, circular-reference/non-JSON fallback, `AsyncSchedulerPort` `FakeClipboardPort` success and `fail_with` containment
- **Pass-Criteria**: SHALL hold: depth and toggle visibility match expectations; keys/values escape as text nodes; circular/non-JSON values render fallback text; clipboard failure raises zero unhandled exceptions.

#### Scenario: Traced requirement 005 holds

- **WHEN** `JsonViewer` renders nested dicts, HTML strings, circular/non-JSON data, toggles nodes, and copies under succeeding and failing `FakeClipboardPort`
- **THEN** visibility, escaping, fallback text, and contained copy failure SHALL hold

### Requirement: StatusBox state transitions verification [TEST-UISCI-006]

- **Traces**: `REQ-UISCI-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `"running"` expanded, `"complete"` auto-collapse, manual override, `"error"` stays expanded, `"complete" -> "running"` re-expand
- **Pass-Criteria**: SHALL hold: `"running"` starts expanded; `"complete"` collapses unless overridden; `"error"` stays expanded; `"complete" -> "running"` re-expands.

#### Scenario: Traced requirement 006 holds

- **WHEN** `StatusBox` transitions `"running" -> "complete" -> "running"` and `"running" -> "error"` plus manual toggle
- **THEN** indicators and expanded state SHALL match the pass criteria

### Requirement: Science and rich-view API and three-namespace parity verification [TEST-UISCI-007]

- **Traces**: `REQ-UISCI-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation and `headless-*`/`webcompy-*` tags for all 5 components
- **Pass-Criteria**: SHALL hold: all 5 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), register `headless-*`/`webcompy-*`, and satisfy 3-namespace parity.

#### Scenario: Traced requirement 007 holds

- **WHEN** all 5 components are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly

### Requirement: Figure Matplotlib and PIL coercion verification [TEST-UISCI-008]

- **Traces**: `REQ-UISCI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; Matplotlib `Figure`/`Axes`, PIL `Image`, single `savefig()`/`save()`, PNG/SVG, `dpi`, `close_figure` (`pyplot` loaded/unloaded), `downloadable`, live `Signal`
- **Pass-Criteria**: SHALL hold: one `savefig()`/`save()` per assign; `downloadable=True` default; SVG MIME; `dpi` forwarded; `pyplot` never imported.

#### Scenario: Traced requirement 008 holds

- **WHEN** `Figure` renders static and signalled Matplotlib `Figure`/`Axes` and PIL `Image` objects with PNG/SVG, `dpi`, and `close_figure` combinations and triggers download
- **THEN** single-pass coercion, MIME types, `dpi` forwarding, safe `close_figure`, and default download enablement SHALL hold
