## ADDED Requirements

### Requirement: Figure Matplotlib and PIL coercion verification [TEST-UISCI-008]

- **Traces**: `REQ-UISCI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; Matplotlib `Figure`/`Axes`, PIL `Image`, single `savefig()`/`save()`, PNG/SVG, `dpi`, `close_figure` (`pyplot` loaded/unloaded), `downloadable`, live `Signal`
- **Pass-Criteria**: SHALL hold: one `savefig()`/`save()` per assign; `downloadable=True` default; SVG MIME; `dpi` forwarded; `pyplot` never imported.

#### Scenario: Traced requirement 008 holds

- **WHEN** `Figure` renders static and signalled Matplotlib `Figure`/`Axes` and PIL `Image` objects with PNG/SVG, `dpi`, and `close_figure` combinations and triggers download
- **THEN** single-pass coercion, MIME types, `dpi` forwarding, safe `close_figure`, and default download enablement SHALL hold
