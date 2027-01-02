---
title: Charts & Science
description: SVG charts, figures, math, and Markdown from webcompy.ui for data-rich, offline-friendly pages.
---

# Charts & Science

The chart and scientific components from `webcompy.ui` render structured data as accessible SVG, display images with captions and downloads, typeset LaTeX as MathML Core, and render Markdown strings. Every component below works fully offline: chart data is passed in as rows and media payloads as bytes, with no remote fetching required.

## Component overview

| Component | Purpose | Key props |
|---|---|---|
| `LineChart` | Multi-series line chart over categorical or numeric `x` values | `data`, `x`, `y`, `max_rows`, `title`, `aria_label`, `legend` |
| `BarChart` | Grouped bars per category and series | `data`, `x`, `y`, `max_rows`, `title`, `aria_label`, `legend` |
| `AreaChart` | Filled series over time-like categories | `data`, `x`, `y`, `max_rows`, `title`, `aria_label`, `legend` |
| `ScatterChart` | Points showing correlation between two numeric fields | `data`, `x`, `y`, `max_rows`, `title`, `aria_label`, `legend` |
| `Figure` | Image with caption, zoom modal, and optional download | `src`, `alt`, `mime_type`, `dpi`, `close_figure`, `caption`, `zoomable`, `downloadable`, `filename` |
| `Math` | LaTeX expression rendered as MathML Core, inline or block | `latex`, `display` |
| `Markdown` | Sanitized Markdown string with prose styling | `content`, `heading_ids`, `code_blocks`, `copyable_code_blocks` |

## Live example

Switch datasets on each chart, zoom and download the figure, edit the LaTeX and Markdown sources, and try the malformed-LaTeX fallback button below.

## Notes & caveats

- Chart `data` accepts row mappings, dataclasses, `to_dict()` objects, signals, query results, pandas or polars `DataFrame` objects, PyArrow `Table`/`RecordBatch` objects, `ArrowTableBytes`, non-empty columnar mappings, and 1D/2D NumPy `ndarray` objects (a 1D array maps to a single `"value"` column over index `0..n-1`). The `x` key and every key in `y` must exist on the normalized rows; switching datasets means switching `data` and `y` together. Set `max_rows` only when you want an explicit row cap (`None` by default).
- `Figure` accepts URLs, binary buffers, Matplotlib `Figure`/`Axes` objects, and PIL `Image` objects (coerced once per assignment without importing optional libraries; `downloadable` defaults to `True` for binary or coerced image output). Set `dpi` for Matplotlib resolution and `close_figure=True` to close via an already-loaded `matplotlib.pyplot`. Inside Web Workers, return rendered PNG or SVG `bytes` rather than live Matplotlib figure objects.
- `Figure` rejects `data:` URIs. Pass bytes with an explicit `mime_type` (for example inline SVG bytes with `image/svg+xml`) and the component converts them to a `blob:` URL internally.
- Malformed or unsafe LaTeX never breaks rendering: `Math` falls back to escaped source text (`data-state="fallback"`).
- `Markdown` content is sanitized before rendering. Set `heading_ids=True` for slug heading ids on headings and `copyable_code_blocks=True` for copy buttons on fenced code.

## Next steps

- Explore related data display components in [Data](/documents/ui/data).
- See media players and the streaming chat demo in [Media & Chat](/documents/ui/media-and-chat).
- Understand headless versus themed layering in the [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
