# ui-science-and-rich-views-testing Specification

## Purpose

Verification specification for `ui-science-and-rich-views`: maps `REQ-UISCI-001` through `REQ-UISCI-006` 1-to-1 to deterministic tier-1 tests covering `Figure`, `Math` (MathML Core + XML escaping + DI `MathRenderer`), sanitized `Markdown`, `JsonViewer`, `StatusBox`, and three-namespace parity.

## ADDED Requirements

### Requirement: Figure Blob lifecycle, SSR noop, zoom Modal, and DownloadPort verification [TEST-UISCI-001]

- **Traces**: `REQ-UISCI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `use_blob_url` macro-task revocation on update and sync on unmount, SSR `noop` (no `<img src="None">`), `loading=True` overlay, zoom `Modal`, `FakeDownloadPort` `.png`/`.svg`
- **Pass-Criteria**: SHALL hold: update schedules macro-task revocation, unmount revokes synchronously, SSR omits `<img src="None">`, zoom opens `Modal`, and `FakeDownloadPort` records MIME-aware `.png`/`.svg` downloads.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Figure` updates reactive PNG/SVG bytes, renders in SSR, toggles zoom, triggers download under `FakeDownloadPort`, and unmounts
- **THEN** Blob revocation timing, SSR output, `Modal` visibility, and `FakeDownloadPort` downloads SHALL satisfy the pass criteria

### Requirement: Math pure-Python LaTeX-to-MathML Core and XML escaping verification [TEST-UISCI-002]

- **Traces**: `REQ-UISCI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; inline/block `display`, `\frac`/`\sqrt`/`^`/`_`/Greek/`\sum`/`\int`/matrices, strict XML/HTML escaping (no `<script>` or `javascript:`), malformed fallback
- **Pass-Criteria**: SHALL hold: valid expressions emit valid `<math xmlns="http://www.w3.org/1998/Math/MathML">` tags; all text/attributes are XML-escaped with zero raw HTML or `javascript:`; malformed LaTeX falls back without raising.

#### Scenario: Traced requirement 002 holds

- **WHEN** `Math` renders valid LaTeX, malformed LaTeX, and adversarial `<script>`/`javascript:` strings
- **THEN** MathML tags, strict XML escaping, and safe fallback SHALL match the pass criteria

### Requirement: MathRenderer DI override verification [TEST-UISCI-003]

- **Traces**: `REQ-UISCI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `MATH_RENDERER_KEY` and `MathRenderer` in `webcompy.ui.math`, default renderer when unset, custom `MathRenderer` returning `ElementAbstract`
- **Pass-Criteria**: SHALL hold: providing a custom `MathRenderer` via `MATH_RENDERER_KEY` invokes `render(latex, display=...)` and mounts its returned `ElementAbstract`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `Math` renders with and without `MATH_RENDERER_KEY` provided in DI
- **THEN** default MathML rendering and custom `ElementAbstract` override SHALL both hold

### Requirement: Reactive sanitized ui.Markdown verification [TEST-UISCI-004]

- **Traces**: `REQ-UISCI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static `str`, reactive `Signal[str]` updates via `webcompy.template.render_markdown`, prose classes, `<script>` (including block-level) and `javascript:`/`data:`/`vbscript:` XSS stripping
- **Pass-Criteria**: SHALL hold: signal updates re-render DOM with prose classes, block/inline `<script>` elements are stripped without raising, and dangerous link schemes are neutralized.

#### Scenario: Traced requirement 004 holds

- **WHEN** `ui.Markdown` renders static, reactive, and XSS payloads (`<script>`, `javascript:`, `data:`, `vbscript:`)
- **THEN** DOM updates, prose classes, and XSS sanitization SHALL satisfy the pass criteria

### Requirement: JsonViewer depth, toggle, and copy verification [TEST-UISCI-005]

- **Traces**: `REQ-UISCI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; nested dict/list/scalar rendering, `expand_depth=0`/`1`/`2`, node expand/collapse toggle, `FakeClipboardPort` copy-path and copy-JSON
- **Pass-Criteria**: SHALL hold: nodes deeper than `expand_depth` start collapsed, toggling reveals child entries, and copy actions write exact JSON path or JSON text to `FakeClipboardPort`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `JsonViewer` mounts with nested data, toggles a node, and triggers copy actions
- **THEN** visibility and `FakeClipboardPort` writes SHALL match the pass criteria

### Requirement: StatusBox state transitions and three-namespace parity verification [TEST-UISCI-006]

- **Traces**: `REQ-UISCI-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `running`/`complete`/`error` states, auto-collapse, manual override, `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace parity for all 5 components
- **Pass-Criteria**: SHALL hold: `running` starts expanded, `complete` collapses unless overridden, `error` stays expanded; all 5 components append `cls`/`cls_*`, reject `class_name` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 006 holds

- **WHEN** `StatusBox` transitions across states and all 5 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports across `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless`
- **THEN** collapse behavior, `cls` pass-through, `TypeError` rejection, and three-namespace identity/separation parity SHALL hold
