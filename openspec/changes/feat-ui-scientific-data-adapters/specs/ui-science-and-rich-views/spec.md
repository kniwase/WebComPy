## ADDED Requirements

### Requirement: Figure SHALL coerce Matplotlib and PIL objects in a single pass [REQ-UISCI-008]

- **Boundary**: `api`

`Figure` SHALL accept Matplotlib `Figure`/`Axes` and PIL `Image` objects without importing optional libraries, converting each assignment once into image bytes (`image/png` default, `image/svg+xml` when requested) without retaining the raw figure reference, supporting `dpi` and `close_figure` (via already-loaded `matplotlib.pyplot` only), and defaulting `downloadable` to `True` for coerced binary output.

#### Scenario: [API] Figure coerces Matplotlib and PIL sources once with dpi, close_figure, and download defaults

- **WHEN** `Figure` renders a Matplotlib `Figure`, a Matplotlib `Axes`, a PIL `Image`, and a reactive `Signal` replacing one figure with another, with default PNG versus `mime_type="image/svg+xml"`, `dpi=150`, and `close_figure=False` versus `close_figure=True` (with `matplotlib.pyplot` absent and present in loaded modules)
- **THEN** each figure assignment SHALL invoke `savefig()`/`save()` exactly once across rendering, state resolution, and download, `downloadable` SHALL default to `True`, SVG requests SHALL emit `"image/svg+xml"`, `dpi=150` SHALL forward to `savefig()`, `close_figure=True` SHALL close only via already-loaded `matplotlib.pyplot` without importing it, and raw figure references SHALL NOT be retained in local state
