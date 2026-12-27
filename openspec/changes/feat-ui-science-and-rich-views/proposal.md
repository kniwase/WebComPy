# Proposal: Scientific Figures, Native MathML, Markdown, JSON Viewer, and StatusBox

## Why

Scientific computing, data notebooks, and AI analysis apps built with Pyodide frequently display rendered plots (`matplotlib` PNG/SVG bytes), mathematical equations, live Markdown outputs, nested JSON payloads, and multi-step execution logs. Shipping `Figure`, `Math` (zero-dependency pure-Python LaTeX-to-MathML Core with a pluggable `MathRenderer` DI protocol), `Markdown`, `JsonViewer`, and `StatusBox` directly in `webcompy.ui` gives Python developers rich analytical views without pulling external JavaScript bundles.

## What Changes

- **`Figure`**: Displays PNG/SVG bytes or image URLs with `alt` text, `use_blob_url` lifecycle management (static `bytes` wrapped internally or reactive `Signal[bytes]`, explicit/setup-inferred `mime_type`, macro-task revocation on update, synchronous revocation on unmount, SSR `noop` omitting `<img src="None">`), SVG rendered exclusively via `<img src="blob:...">` (never inline `<svg>`), loading overlay, optional caption, zoom `Modal`, and MIME-aware download via `webcompy.files.download_bytes` (`DownloadPort`, explicit `"image/png"` / `"image/svg+xml"`).
- **`Math` & `MathRenderer` DI protocol**: Zero-dependency pure-Python LaTeX-to-native MathML Core renderer supporting inline and block display math (`\frac`, `\sqrt`, superscripts/subscripts, Greek symbols, operators, `\sum`, `\int`, `\prod`, matrices, delimiters, `\text`, `\mathbf`) with strict HTML/XML escaping (forbidding raw HTML, `href`/`on*`, and `javascript:`/`data:`/`vbscript:` schemes) and bounded recursion depth fallback, plus a lazily loaded injectable `MathRenderer` protocol (`MATH_RENDERER_KEY: InjectKey[MathRenderer]` in `webcompy.ui.math`) returning `webcompy.elements.types.ElementAbstract`.
- **`Markdown` UI component**: Reactive component accepting `str` or `Signal[str]`/`Computed[str]`, pre-sanitizing raw HTML outside inline code spans and fenced code blocks (stripping `REJECTED_TAGS` `script`/`style`/`iframe`/`noembed`/`noframes`/`xmp`, raw `on*` attributes, and `javascript:`/`data:`/`vbscript:` schemes on `href`/`src`, neutralizing untrusted `{{ }}`/`{% %}` and unknown hyphenated tags, escaping malformed raw HTML) before delegating to `webcompy.template.render_markdown`.
- **`JsonViewer`**: Collapsible tree viewer for JSON-compatible Python data (`dict`, `list`, primitives, with cycle/non-JSON fallback and text-node escaping) with configurable initial expand depth and `AsyncSchedulerPort`-scheduled `ClipboardPort` copy actions.
- **`StatusBox`**: Collapsible multi-step execution status container (`running`, `complete`, `error`) with step indicators and automatic expand/collapse transitions (staying expanded on `"error"` and re-expanding on `"complete" -> "running"`).
- **Three-namespace parity**: All 5 components use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## Behavior Boundaries Affected

- `api`: Adds `Figure`, `Math`, `MathRenderer`, `MATH_RENDERER_KEY`, `Markdown`, `JsonViewer`, and `StatusBox` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (with lazy `webcompy.ui.math`).
- `end-user`: Provides zoomable/downloadable scientific figures, native browser-rendered math equations, pre-sanitized reactive Markdown, interactive collapsible JSON trees, and live step-progress containers.
- `contract`: Guarantees zero external JS dependencies, strict XML escaping and bounded recursion in default MathML Core rendering, `InjectKey[MathRenderer]` returning `ElementAbstract`, `use_blob_url` + `DownloadPort` lifecycle in `Figure`, and pre-sanitization before `render_markdown()` in `ui.Markdown`.

## Non-goals

- Interactive WebGL/Canvas charting libraries or full TeX macro programming engines.
- Modifying `webcompy.template.render_markdown` or `template-engine` contracts.
- Chat threads or code editors (covered by `feat-ui-advanced-and-chat`).
