# ui-science-and-rich-views Specification

## Purpose

Scientific and rich-content UI components (`Figure`, `Math` with pure-Python MathML Core and DI `MathRenderer`, `Markdown`, `JsonViewer`, `StatusBox`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: Figure SHALL manage Blob URLs, loading overlay, zoom Modal, and MIME-aware download [REQ-UISCI-001]

- **Boundary**: `end-user`

`Figure` SHALL render PNG/SVG `bytes` or URLs inside `<figure>`/`<figcaption>`, manage `bytes` via `use_blob_url` (macro-task revocation on update, synchronous revocation on unmount, SSR `noop` omitting `<img src="None">`), show a loading overlay when `loading=True`, open a zoom `Modal`, and download via `download_bytes` (`DownloadPort`) with MIME-aware extension (`.png`/`.svg`).

#### Scenario: [EndUser] Figure revokes Blob URLs via use_blob_url, handles SSR noop, and downloads via DownloadPort

- **WHEN** `Figure` updates `Signal[bytes]`, unmounts, renders in SSR, activates zoom, and triggers download for PNG and SVG bytes under `FakeDownloadPort`
- **THEN** prior Blob URLs SHALL revoke via macro-task on update and synchronously on unmount, SSR SHALL omit `<img src="None">`, zoom `Modal` SHALL open, and `FakeDownloadPort` SHALL record `.png`/`.svg` filenames

### Requirement: Math SHALL render LaTeX expressions to native MathML Core with strict XML escaping [REQ-UISCI-002]

- **Boundary**: `api`

`Math` SHALL convert LaTeX expressions to `<math xmlns="http://www.w3.org/1998/Math/MathML">` (`display="inline"|"block"`) in pure Python supporting `\frac`, `\sqrt`, `^`/`_`, Greek symbols, `\sum`/`\int`, matrices, and delimiters, strictly HTML/XML-escaping every text and attribute value (forbidding raw HTML and `javascript:` schemes), and falling back to escaped source text on syntax errors.

#### Scenario: [API] Math compiles LaTeX to escaped MathML Core without raw HTML injection

- **WHEN** `Math(r"\frac{x^2 + 1}{\sqrt{y}}", display=True)` and adversarial input containing `<script>` or `javascript:` are rendered
- **THEN** valid input SHALL emit `<math display="block">` with `<mfrac>`, `<msup>`, `<msqrt>`, and adversarial or malformed input SHALL escape all text/attributes with zero raw `<script>` or `javascript:` attributes

### Requirement: Math SHALL support a pluggable MathRenderer DI protocol [REQ-UISCI-003]

- **Boundary**: `contract`

`webcompy.ui.math` SHALL export `MathRenderer` (protocol `render(latex: str, *, display: bool) -> ElementAbstract`) and `MATH_RENDERER_KEY` (`InjectionKey[MathRenderer]`), which `Math` SHALL consult when provided in DI scope, defaulting to the built-in pure-Python MathML Core renderer when absent.

#### Scenario: [Contract] Custom DI MathRenderer overrides default MathML renderer

- **WHEN** a custom `MathRenderer` is provided via `MATH_RENDERER_KEY` in DI and `Math("E = mc^2", display=False)` renders
- **THEN** `Math` SHALL invoke `MathRenderer.render("E = mc^2", display=False)` and render the returned `ElementAbstract`

### Requirement: Markdown SHALL reactively render sanitized Markdown strings with prose styling [REQ-UISCI-004]

- **Boundary**: `api`

`ui.Markdown` SHALL accept `str` or reactive `Signal[str]`/`Computed[str]`, delegate parsing to `webcompy.template.render_markdown` without altering `template-engine` contracts, sanitize output by stripping `<script>` elements (handling block-level `<script>` without raising) and `javascript:`/`data:`/`vbscript:` link schemes, apply prose classes in themed mode, and update on signal change.

#### Scenario: [API] Reactive Markdown updates DOM on signal mutation and sanitizes XSS payloads

- **WHEN** `ui.Markdown(content_signal)` updates from `"# One"` to `"## Two\n<script>alert(1)</script>\n[x](javascript:alert(1))"`
- **THEN** the rendered DOM SHALL update to `<h2>Two</h2>`, strip `<script>` without raising, and neutralize `javascript:`/`data:`/`vbscript:` links

### Requirement: JsonViewer SHALL render a collapsible JSON tree with depth control and copy actions [REQ-UISCI-005]

- **Boundary**: `end-user`

`JsonViewer` SHALL display nested `dict`, `list`, and scalar values as an interactive collapsible tree respecting `expand_depth`, allow toggling individual nodes, and support copying a node's JSON path or serialized JSON via `ClipboardPort` (`CLIPBOARD_PORT_KEY`).

#### Scenario: [EndUser] JsonViewer respects initial expand_depth and toggles nested nodes

- **WHEN** `JsonViewer(data={"a": {"b": 1}}, expand_depth=1)` renders and the user expands `"a"`
- **THEN** `"b"` SHALL be hidden initially and become visible after expanding `"a"`

### Requirement: StatusBox SHALL display collapsible multi-step logs and all components SHALL export across three namespaces [REQ-UISCI-006]

- **Boundary**: `end-user`

`StatusBox` SHALL render a collapsible container with `state` (`"running"`, `"complete"`, `"error"`), starting expanded while `"running"` and collapsing on `"complete"` unless toggled manually. All 5 components SHALL accept `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

#### Scenario: [EndUser] StatusBox transitions from running to complete and three-namespace cls parity holds

- **WHEN** `StatusBox` transitions `state` from `"running"` to `"complete"` without manual override and all 5 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports
- **THEN** its indicator SHALL update to `"complete"`, the step list SHALL collapse, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and all 5 components SHALL satisfy `ui.<Name> is ui.components.<Name>` and `ui.<Name> is not ui.headless.<Name>`
