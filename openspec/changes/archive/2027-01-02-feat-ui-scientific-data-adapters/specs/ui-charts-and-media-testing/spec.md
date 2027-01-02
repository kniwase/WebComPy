## ADDED Requirements

### Requirement: Chart scientific tabular adapter verification [TEST-UICHART-008]

- **Traces**: `REQ-UICHART-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pandas/polars/PyArrow/`ArrowTableBytes`, columnar `Mapping`, 1D single `"value"` series, 2D/0D/3D `ndarray`, `max_rows`, live `Signal`/`QueryResult` `TypeError`/`ValueError` fail-closed
- **Pass-Criteria**: SHALL hold: 1D `ndarray` plots exactly one `"value"` series; `max_rows` caps or rejects; invalid static shapes raise; live `TypeError`/`ValueError` clears to `"empty"` before reporting.

#### Scenario: Traced requirement 008 holds

- **WHEN** charts render scientific tabular inputs, 1D/2D/0D/3D `ndarray`s, `max_rows`, legacy invalid inputs, and live `TypeError`/`ValueError` updates
- **THEN** single-series 1D geometry, normalized series, caps, rejections, and live fail-closed clearing SHALL hold
