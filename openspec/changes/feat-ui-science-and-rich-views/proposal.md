# Proposal: Scientific Figures, Native MathML, Markdown, JSON Viewer, and StatusBox

## Why

Scientific computing, data notebooks, and AI analysis apps built with Pyodide frequently display rendered plots (`matplotlib` PNG/SVG bytes), mathematical equations, live Markdown outputs, nested JSON payloads, and multi-step execution logs. Shipping `Figure`, `Math` (zero-dependency pure-Python LaTeX-to-MathML Core with a pluggable `MathRenderer` DI protocol), `Markdown`, `JsonViewer`, and `StatusBox` directly in `webcompy.ui` gives Python developers rich analytical views without pulling external JavaScript bundles.

## What Changes

- **`Figure`**: Displays PNG/SVG bytes or image URLs with `use_blob_url` lifecycle management (macro-task revocation on update, synchronous revocation on unmount, SSR `noop` omitting `<img src="None">`), loading overlay, optional caption, zoom `Modal`, and MIME-aware download via `webcompy.files.download_bytes` (`DownloadPort`, `.png`/`.svg`).
- **`Math` & `MathRenderer` DI protocol**: Zero-dependency pure-Python LaTeX-to-native MathML Core renderer supporting inline and block display math (`\frac`, `\sqrt`, superscripts/subscripts, Greek symbols, operators, `\sum`, `\int`, matrices, delimiters) with strict HTML/XML escaping, plus an injectable `MathRenderer` protocol (`MATH_RENDERER_KEY` in `webcompy.ui.math`) returning `ElementAbstract`.
- **`Markdown` UI component**: Reactive component rendering Markdown `str` or `Signal[str]` by delegating to `webcompy.template.render_markdown` with reactive XSS sanitization (`<script>`, `javascript:`/`data:`/`vbscript:` links) inside prose-styled containers.
- **`JsonViewer`**: Collapsible tree viewer for JSON-compatible Python data (`dict`, `list`, primitives) with configurable initial expand depth and `ClipboardPort`-backed copy-path/copy-JSON actions.
- **`StatusBox`**: Collapsible multi-step execution status container (`running`, `complete`, `error`) with step indicators and automatic expand/collapse transitions.
- **Three-namespace parity**: All 5 components export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## Behavior Boundaries Affected

- `api`: Adds `Figure`, `Math`, `MathRenderer`, `MATH_RENDERER_KEY`, `Markdown`, `JsonViewer`, and `StatusBox` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
- `end-user`: Provides zoomable/downloadable scientific figures, native browser-rendered math equations, sanitized reactive Markdown, interactive collapsible JSON trees, and live step-progress containers.
- `contract`: Guarantees zero external JS dependencies and strict XML escaping for default MathML Core rendering, `use_blob_url` + `DownloadPort` lifecycle in `Figure`, and XSS sanitization in `ui.Markdown`.

## Non-goals

- Interactive WebGL/Canvas charting libraries or full TeX macro programming engines.
- Modifying `webcompy.template.render_markdown` or `template-engine` contracts.
- Chat threads or code editors (covered by Change 7).
