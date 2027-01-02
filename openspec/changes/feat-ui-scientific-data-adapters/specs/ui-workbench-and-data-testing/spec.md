## ADDED Requirements

### Requirement: DataTable scientific tabular adapter verification [TEST-UIDATA-009]

- **Traces**: `REQ-UIDATA-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DataFrame`, Arrow, columnar `Mapping`, 1D/2D/0D/3D `ndarray`, 0-row CSV headers, `max_rows`, `{}`/`{"a": 1}`/`[1, 2, 3]`
- **Pass-Criteria**: SHALL hold: shapes normalize without optional imports; 0-row headers/CSV render; `max_rows` caps or rejects; bad shapes raise `TypeError`/`ValueError`.

#### Scenario: Traced requirement 009 holds

- **WHEN** `DataTable` renders all duck-typed scientific inputs, 0-row schemas, `max_rows` bounds, mismatched columns, 0D/3D `ndarray`s, and legacy invalid inputs
- **THEN** normalized rows, headers, CSV header export, row caps, zero optional-library imports, and exact `TypeError`/`ValueError` rejections SHALL hold
