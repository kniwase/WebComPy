## ADDED Requirements

### Requirement: DataTable controlled pagination, sorting, export, and SWR verification [TEST-UIDATA-010]

- **Traces**: `REQ-UIDATA-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `manual` overrides, `total_rows` (`0`/`None`/negative/signal), non-slicing, page-local `row_key=None`, controlled `page`/sort callbacks without pre-write, `on_export`, `loading`/`fetching` SWR
- **Pass-Criteria**: SHALL hold: manual overrides apply; pagination skips slicing and keys by page-local position; callbacks receive next values without pre-writes; `on_export` replaces CSV; SWR indicators keep rows mounted.

#### Scenario: Traced requirement 010 holds

- **WHEN** headless and themed `DataTable` instances exercise manual flags, `total_rows` boundaries, controlled `page`/`sort`, `on_export`, and `loading`/`fetching`
- **THEN** every DOM attribute, row slice, callback payload, non-pre-write guarantee, and SWR indicator SHALL match pass criteria

### Requirement: DataTable debounced controlled filtering verification [TEST-UIDATA-011]

- **Traces**: `REQ-UIDATA-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `draft_filter`, virtual-clock `filter_debounce_ms`, rapid-input/unmount cancel, echo-back suppression, programmatic sync, atomic `on_filter_change`, `TypeError`/`ValueError`
- **Pass-Criteria**: SHALL hold: only the latest input commits after debounce; unmount cancels pending timer; echo-back is suppressed; `on_page_change(1)` does not co-fire; invalid delays raise `TypeError`/`ValueError`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `DataTable` runs rapid typing, unmount, echo-back, programmatic external filter updates, and invalid `filter_debounce_ms` under `FakeTransitionPort`
- **THEN** timer cancellation, echo-back suppression, draft sync, atomic notification, and validation errors SHALL hold
