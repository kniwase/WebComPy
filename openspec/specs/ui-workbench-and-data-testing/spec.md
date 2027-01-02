# ui-workbench-and-data-testing Specification

## Purpose

Verification specification for `ui-workbench-and-data`: maps `REQ-UIDATA-001` through `REQ-UIDATA-011` 1-to-1 to deterministic tier-1 tests covering `SplitPane`, `DataTable` (`QueryResult[R]`, CSV export, controlled/manual mode), `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`, and three-namespace export parity.

## Requirements

### Requirement: SplitPane resizable separator verification [TEST-UIDATA-001]

- **Traces**: `REQ-UIDATA-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; horizontal (`ArrowRight`/`ArrowLeft`) and vertical (`ArrowUp`/`ArrowDown`), `aria-orientation`/`aria-valuemin`/`aria-valuemax`/`aria-valuenow`, `[min_ratio, max_ratio]` clamping, pointer drag
- **Pass-Criteria**: SHALL hold: `role="separator"` exposes matching orientation and bounds attributes; arrow keys and drag adjust ratio clamped within `[min_ratio, max_ratio]`.

#### Scenario: Traced requirement 001 holds

- **WHEN** horizontal and vertical `SplitPane` instances receive arrow keys and pointer drag events reaching bounds
- **THEN** ARIA attributes and clamped ratios SHALL match the pass criteria

### Requirement: DataTable row normalization and QueryResult verification [TEST-UIDATA-002]

- **Traces**: `REQ-UIDATA-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Mapping`/`@dataclass`/`.to_dict()`/`QueryResult[R]`, `is_loading`/`is_fetching`/`is_stale`/`error` retry via `AsyncSchedulerPort`, `None`/`[]` empty states, non-sequence `TypeError`
- **Pass-Criteria**: SHALL hold: all row forms normalize to mappings; `QueryResult[R]` states render matching views and Retry schedules `refetch()`; non-sequence `data` raises `TypeError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `DataTable` renders `QueryResult[R]` state transitions, `@dataclass` rows, empty lists, and non-sequence `123`
- **THEN** every rendered state, `refetch()` call, and `TypeError` SHALL match the pass criteria

### Requirement: DataTable pipeline and CSV export verification [TEST-UIDATA-003]

- **Traces**: `REQ-UIDATA-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `row_key`, `filter->sort->paginate`, `aria-sort` cycle, selection reset, `FakeDownloadPort` RFC 4180 CSV (`text/csv;charset=utf-8`), SSR no-op
- **Pass-Criteria**: SHALL hold: selection resets on filter/page change; `aria-sort` cycles `none->ascending->descending->none`; `FakeDownloadPort.downloads` records CSV with `text/csv;charset=utf-8`; SSR no-ops.

#### Scenario: Traced requirement 003 holds

- **WHEN** `DataTable` filters, selects, paginates, toggles sorting three times, and exports CSV in test and SSR modes
- **THEN** row order, selection reset, `aria-sort`, recorded CSV MIME/content, and SSR no-op SHALL hold

### Requirement: Pagination controls verification [TEST-UIDATA-004]

- **Traces**: `REQ-UIDATA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `total_pages` `0`/`1`/`10`, out-of-range page clamping, Previous/Next disable, `aria-current="page"`, ellipsis collapse
- **Pass-Criteria**: SHALL hold: `total_pages <= 1` disables both buttons; out-of-range pages clamp to `[1, max(1, total_pages)]`; Next moves `aria-current="page"`; distant pages show ellipsis.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Pagination` renders `total_pages` `0`, `1`, and `10` with in-range and out-of-range pages and clicks Next
- **THEN** disabled states, clamped page, ellipsis, and `aria-current` SHALL hold

### Requirement: Stat inverse delta and SVG sparkline verification [TEST-UIDATA-005]

- **Traces**: `REQ-UIDATA-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `delta` positive/negative/`0` neutral, `inverse=True`, `<svg><polyline>` normal/constant/empty series
- **Pass-Criteria**: SHALL hold: `delta=0` emits `data-trend="neutral"`; `inverse=True` flips non-zero polarity; constant series emits finite midline `<polyline>`; empty series omits `<svg>`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Stat` renders normal, inverse, zero-delta, constant-series, and empty-series configurations
- **THEN** `data-trend` and SVG output SHALL match the pass criteria

### Requirement: KeyValue definition list and copy verification [TEST-UIDATA-006]

- **Traces**: `REQ-UIDATA-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `<dl>`/`<dt>`/`<dd>`, `str()` coercion (`42` -> `"42"`), `AsyncSchedulerPort` `FakeClipboardPort` success and `fail_with` containment
- **Pass-Criteria**: SHALL hold: `<dt>`/`<dd>` render in order; clicking copy records `"42"` in `FakeClipboardPort.written`; `fail_with` produces zero unhandled task exceptions.

#### Scenario: Traced requirement 006 holds

- **WHEN** `KeyValue` renders `("Model", "v2")` and `("Seed", 42)` and clicks copy against succeeding and failing `FakeClipboardPort`
- **THEN** definition-list markup, coerced clipboard string, and contained failure SHALL hold

### Requirement: EmptyState and Chip verification [TEST-UIDATA-007]

- **Traces**: `REQ-UIDATA-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `EmptyState` title/description/icon/action slots, `Chip` `on_remove` single invocation
- **Pass-Criteria**: SHALL hold: `EmptyState` renders all provided slots; clicking `Chip` dismiss invokes `on_remove` once.

#### Scenario: Traced requirement 007 holds

- **WHEN** `EmptyState` renders slots and `Chip` dismiss is clicked
- **THEN** slots and single `on_remove` invocation SHALL hold

### Requirement: Workbench and data API and three-namespace parity verification [TEST-UIDATA-008]

- **Traces**: `REQ-UIDATA-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation and `headless-*`/`webcompy-*` tags for all 7 components
- **Pass-Criteria**: SHALL hold: all 7 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), register `headless-*`/`webcompy-*`, and satisfy 3-namespace parity.

#### Scenario: Traced requirement 008 holds

- **WHEN** all 7 components are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly

### Requirement: DataTable scientific tabular adapter verification [TEST-UIDATA-009]

- **Traces**: `REQ-UIDATA-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DataFrame`, Arrow, columnar `Mapping`, 1D/2D/0D/3D `ndarray`, 0-row CSV headers, `max_rows`, `{}`/`{"a": 1}`/`[1, 2, 3]`
- **Pass-Criteria**: SHALL hold: shapes normalize without optional imports; 0-row headers/CSV render; `max_rows` caps or rejects; bad shapes raise `TypeError`/`ValueError`.

#### Scenario: Traced requirement 009 holds

- **WHEN** `DataTable` renders all duck-typed scientific inputs, 0-row schemas, `max_rows` bounds, mismatched columns, 0D/3D `ndarray`s, and legacy invalid inputs
- **THEN** normalized rows, headers, CSV header export, row caps, zero optional-library imports, and exact `TypeError`/`ValueError` rejections SHALL hold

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
