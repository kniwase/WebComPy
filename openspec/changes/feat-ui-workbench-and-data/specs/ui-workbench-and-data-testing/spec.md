# ui-workbench-and-data-testing Specification

## Purpose

Verification specification for `ui-workbench-and-data`: maps `REQ-UIDATA-001` through `REQ-UIDATA-007` 1-to-1 to deterministic tier-1 tests covering `SplitPane`, `DataTable` (`QueryResult[R]`, `row_key`, `DownloadPort`), `Pagination`, `Stat`, `KeyValue` (`ClipboardPort`), `EmptyState`, `Chip`, and three-namespace parity.

## ADDED Requirements

### Requirement: SplitPane keyboard and pointer resize verification [TEST-UIDATA-001]

- **Traces**: `REQ-UIDATA-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="separator"`, `horizontal`/`vertical` orientations, `[min_ratio, max_ratio]` clamping, arrow-key and pointer-drag updates
- **Pass-Criteria**: SHALL hold: arrow keys and pointer drags update split ratio and `aria-valuenow` while clamping strictly within `[min_ratio, max_ratio]`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `SplitPane` receives arrow-key and drag events across interior and boundary ratios
- **THEN** ratio clamping and ARIA attributes SHALL satisfy the pass criteria

### Requirement: DataTable row normalization and QueryResult state verification [TEST-UIDATA-002]

- **Traces**: `REQ-UIDATA-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Mapping`/`@dataclass`/`.to_dict()` normalization, `QueryResult[R]` `is_loading`/`is_fetching`/`error`/`refetch()`/`data=None` states, `ColumnConfig` vs inferred keys
- **Pass-Criteria**: SHALL hold: `DataTable` normalizes all 3 Python row forms and renders `QueryResult[R]` loading, error (calling `refetch()`), empty/`None`, and resolved row states deterministically.

#### Scenario: Traced requirement 002 holds

- **WHEN** `DataTable` mounts with `Mapping`, `@dataclass`, `.to_dict()`, and a `QueryResult[R]` across loading, error, `None`, and resolved states
- **THEN** rendered states, `refetch()` invocation, and columns SHALL satisfy the pass criteria

### Requirement: DataTable pipeline, row_key, selection, and DownloadPort CSV verification [TEST-UIDATA-003]

- **Traces**: `REQ-UIDATA-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `row_key` reconciliation, `filter -> sort -> paginate` order, `aria-sort`, single/multi selection, `FakeDownloadPort` RFC 4180 CSV, SSR no-op
- **Pass-Criteria**: SHALL hold: rows reconcile by `row_key` in `filter -> sort -> paginate` order, `aria-sort` cycles ascending/descending/none, `FakeDownloadPort` receives RFC 4180 CSV, and SSR export no-ops.

#### Scenario: Traced requirement 003 holds

- **WHEN** `DataTable` filters, sorts, paginates, selects rows, and exports CSV in tier-1 (`FakeDownloadPort`) and SSR
- **THEN** row order, `aria-sort`, selection state, CSV payload, and SSR no-op SHALL hold

### Requirement: Pagination controls and ellipsis verification [TEST-UIDATA-004]

- **Traces**: `REQ-UIDATA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; Previous disabled at page 1, Next disabled at `total_pages`, `aria-current="page"`, ellipsis truncation
- **Pass-Criteria**: SHALL hold: boundary buttons disable at page `1` and `total_pages`, active page has `aria-current="page"`, and distant ranges collapse with ellipsis.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Pagination` navigates across first, middle, and final pages
- **THEN** disabled states, `aria-current="page"`, and ellipsis rendering SHALL hold

### Requirement: Stat inverse delta and SVG sparkline verification [TEST-UIDATA-005]

- **Traces**: `REQ-UIDATA-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; KPI label/value, `delta` with `inverse=False`/`True` polarity, pure-SVG `<svg><polyline>` normalization
- **Pass-Criteria**: SHALL hold: `inverse=True` flips negative delta to `data-trend="positive"`, and `sparkline` renders a normalized `<svg><polyline>`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Stat` renders with positive/negative deltas under `inverse=False` and `inverse=True` and a numeric sparkline
- **THEN** polarity attributes and SVG polyline points SHALL satisfy the pass criteria

### Requirement: KeyValue definition list and ClipboardPort verification [TEST-UIDATA-006]

- **Traces**: `REQ-UIDATA-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `<dl>`/`<dt>`/`<dd>` structure, ordered mapping/sequence inputs, copy button delegating to `FakeClipboardPort`
- **Pass-Criteria**: SHALL hold: `<dl>` renders ordered `<dt>`/`<dd>` pairs and clicking a copy button records the value in `FakeClipboardPort.written`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `KeyValue` renders ordered pairs with `copyable=True` and a copy action is clicked under `FakeClipboardPort`
- **THEN** `<dl>` structure and `FakeClipboardPort.written` SHALL hold

### Requirement: EmptyState, Chip, and three-namespace parity verification [TEST-UIDATA-007]

- **Traces**: `REQ-UIDATA-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `EmptyState` slots, `Chip` `on_remove`, `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace parity for all 7 components
- **Pass-Criteria**: SHALL hold: `EmptyState` renders slots, `Chip` invokes `on_remove` once, and all 7 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 007 holds

- **WHEN** `EmptyState` and `Chip` render, `Chip` dismiss is clicked, and all 7 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports across `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless`
- **THEN** slots, `on_remove` count, `cls` pass-through, `TypeError` rejection, and three-namespace identity/separation parity SHALL hold
