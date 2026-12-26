# ui-science-and-rich-views Specification

## Purpose

Scientific and rich-content UI components (`Figure`, `Math` with pure-Python MathML Core and DI `MathRenderer`, `Markdown`, `JsonViewer`, `StatusBox`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: Figure SHALL manage Blob URLs, loading overlay, zoom Modal, and MIME-aware download [REQ-UISCI-001]

- **Boundary**: `end-user`

`Figure` SHALL render PNG/SVG `bytes` (static or `Signal[bytes]`, wrapped for `use_blob_url` with explicit/setup-inferred `mime_type`) or URLs inside `<figure>`/`<figcaption>` via `<img alt="...">` (never inline `<svg>`). It SHALL revoke replaced Blob URLs via macro-task and on unmount synchronously, omit `<img src="None">` in SSR, show a loading overlay when `loading=True`, open a zoom `Modal`, and pass explicit `"image/png"`/`"image/svg+xml"` to `download_bytes`.

#### Scenario: [EndUser] Figure revokes Blob URLs via use_blob_url, handles SSR noop, and downloads via DownloadPort

- **WHEN** `Figure` updates `Signal[bytes]`, renders SVG bytes with `alt="Plot"`, unmounts, renders in SSR, activates zoom, and triggers download for PNG and SVG bytes under `FakeDownloadPort`
- **THEN** SVG SHALL render via `<img>` with `alt="Plot"`, replaced URLs SHALL revoke via macro-task and unmount synchronously, SSR SHALL omit `<img src="None">`, zoom `Modal` SHALL open, and `FakeDownloadPort.downloads` SHALL record `"image/png"`/`.png` and `"image/svg+xml"`/`.svg`

### Requirement: Math SHALL render LaTeX expressions to native MathML Core with strict XML escaping [REQ-UISCI-002]

- **Boundary**: `api`

`Math` SHALL convert LaTeX to `<math xmlns="http://www.w3.org/1998/Math/MathML">` (`display="inline"|"block"`) in pure Python supporting `\frac`, `\sqrt`, `^`/`_`, Greek symbols, `\sum`/`\int`/`\prod`, matrices, delimiters, `\text`, and `\mathbf`, escaping every text/attribute (forbidding raw HTML, `href`, `on*`, and `javascript:`/`data:`/`vbscript:` schemes), enforcing bounded recursion depth, and falling back to escaped source text on errors.

#### Scenario: [API] Math compiles LaTeX to escaped MathML Core without raw HTML injection

- **WHEN** `Math({"latex": r"\frac{x^2 + 1}{\sqrt{y}}", "display": True})`, `\prod`/`\text`/`\mathbf`, deeply nested braces, and `<script>`/`javascript:`/`data:`/`vbscript:` payloads render
- **THEN** valid math SHALL emit `<math display="block">` with `<mfrac>`, `<msup>`, `<msqrt>`, and adversarial, deeply nested, or malformed input SHALL fall back to strictly escaped text with zero raw HTML or dangerous schemes

### Requirement: Math SHALL support a pluggable MathRenderer DI protocol [REQ-UISCI-003]

- **Boundary**: `contract`

`webcompy.ui.math` (lazily loaded per `INV-ARCH-012`) SHALL export `MathRenderer` (protocol `render(latex: str, *, display: bool) -> webcompy.elements.types.ElementAbstract`) and `MATH_RENDERER_KEY` (`InjectKey[MathRenderer]` from `webcompy.di`), which `Math` SHALL consult when provided in DI scope, defaulting to the built-in pure-Python MathML Core renderer when absent.

#### Scenario: [Contract] Custom DI MathRenderer overrides default MathML renderer

- **WHEN** a custom `MathRenderer` is provided via `MATH_RENDERER_KEY` (`InjectKey`) in DI and `Math({"latex": "E = mc^2", "display": False})` renders
- **THEN** `Math` SHALL invoke `MathRenderer.render("E = mc^2", display=False)` and render the returned `webcompy.elements.types.ElementAbstract`

### Requirement: Markdown SHALL reactively render pre-sanitized Markdown strings with prose styling [REQ-UISCI-004]

- **Boundary**: `api`

`ui.Markdown` SHALL accept `str`, `Signal[str]`, or `Computed[str]`, pre-sanitize raw HTML outside inline/fenced code blocks before calling `webcompy.template.render_markdown`—stripping `script`/`style`/`iframe`/`noembed`/`noframes`/`xmp`, raw `on*` attributes, and `javascript:`/`data:`/`vbscript:` `href`/`src` schemes, neutralizing `{{ }}`/`{% %}` and unknown hyphenated tags, escaping malformed raw HTML—apply prose classes in themed mode, and reactively update.

#### Scenario: [API] Reactive Markdown pre-sanitizes XSS and template hazards while keeping code literals

- **WHEN** `ui.Markdown(content_signal)` updates to include `## Two`, `<script>alert(1)</script>`, `<img src="javascript:alert(1)" onerror="x">`, `[x](javascript:alert(1))`, `{{ expr }}`, `<unknown-el>`, and `` `<script>` ``
- **THEN** it SHALL render `<h2>Two</h2>` without raising, strip/neutralize unsafe HTML/schemes/syntax, preserve literal `` `<script>` `` inside code spans, and update reactively on mutation

### Requirement: JsonViewer SHALL render a collapsible JSON tree with depth control and copy actions [REQ-UISCI-005]

- **Boundary**: `end-user`

`JsonViewer` SHALL display nested `dict`, `list`, and scalar values as an interactive collapsible tree respecting `expand_depth`, escaping all keys/strings as text nodes, rendering deterministic fallback text for circular references and non-JSON values, toggling individual nodes, and scheduling `ClipboardPort.write_text` (`CLIPBOARD_PORT_KEY`) via `AsyncSchedulerPort` without unhandled exceptions on failure.

#### Scenario: [EndUser] JsonViewer respects expand_depth, handles cycles, and schedules safe copy

- **WHEN** `JsonViewer({"data": {"a": {"b": 1}}, "expand_depth": 1})` expands `"a"`, circular/non-JSON values render, and copy runs under failing `FakeClipboardPort`
- **THEN** `"b"` SHALL start hidden and appear after expanding `"a"`, cycles/non-JSON values SHALL render fallback text without raising, and clipboard failure SHALL raise zero unhandled exceptions

### Requirement: StatusBox SHALL display collapsible multi-step logs [REQ-UISCI-006]

- **Boundary**: `end-user`

`StatusBox` SHALL render a collapsible container with `state` (`"running"`, `"complete"`, `"error"`), starting expanded while `"running"`, collapsing on `"complete"` unless manually toggled, staying expanded on `"error"`, and re-expanding on `"complete" -> "running"`.

#### Scenario: [EndUser] StatusBox transitions across running, complete, error, and restart

- **WHEN** `StatusBox` transitions `"running" -> "complete" -> "running"` and `"running" -> "error"` without manual override
- **THEN** its indicator SHALL match each state, `"complete"` SHALL collapse, and `"error"` and restarted `"running"` SHALL stay expanded

### Requirement: Science and rich-view components SHALL enforce cls hooks and three-namespace parity [REQ-UISCI-007]

- **Boundary**: `api`

All 5 components (`Figure`, `Math`, `Markdown`, `JsonViewer`, `StatusBox`) SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui`.

#### Scenario: [API] All 5 science and rich-view components satisfy cls and three-namespace parity

- **WHEN** all 5 components render with `TypedDict` `cls`/`cls_*`, receive legacy `class_name`/`class_*`, and are imported from all three namespaces
- **THEN** `cls`/`cls_*` SHALL follow defaults, legacy props SHALL raise `TypeError`, and all 5 SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element names
