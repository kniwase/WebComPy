## ADDED Requirements

### Requirement: DataTable SHALL support manual and controlled pagination, sorting, export, and SWR flags [REQ-UIDATA-010]

- **Boundary**: `api`

`DataTable` SHALL accept `manual`, `manual_pagination`, `manual_sorting`, `manual_filtering`, `total_rows`, `on_page_change`, `sort_by`, `sort_direction`, `on_sort_change`, `on_export`, `loading`, and `fetching`. Explicit `manual_*` overrides `manual`. Manual pagination skips slicing and keys omitted `row_key` by page-local position. Controlled `page` and sort delegate without pre-writes, `on_export` overrides CSV, and `loading`/`fetching` OR with query flags.

#### Scenario: [API] Controlled pagination, sorting, export, and SWR flags compose without pre-writes

- **WHEN** `DataTable` renders with `manual=True`, explicit `manual_sorting=False`, `total_rows` (`0`, `None`, negative, positive, signal), controlled `page` + `on_page_change` (incl. `ReadonlySignal`), `row_key=None` on page 2, controlled `sort_by`/`sort_direction`/`on_sort_change`, `on_export`, and `loading`/`fetching` with existing rows
- **THEN** explicit `manual_*` SHALL override `manual`, `manual_pagination` SHALL skip slicing with `total_pages=0` for `total_rows<=0` and `len(rows)` for `None`, `row_key=None` SHALL key by page-local `0`-based position, controlled `page` and sort SHALL invoke callbacks without pre-writing external signals or internal state, `on_export` SHALL replace CSV download, and `fetching=True` with `loading=False` SHALL keep rows visible with `data-fetching="true"`, `aria-busy="true"`, and `"Updating…"`

### Requirement: DataTable SHALL support debounced controlled filtering with echo-back suppression and atomic notification [REQ-UIDATA-011]

- **Boundary**: `end-user`

`DataTable` SHALL accept `on_filter_change` and `filter_debounce_ms` (default `0`; `bool`/non-`int` raises `TypeError`, negative raises `ValueError`), keeping the input on a draft state separate from external filter signals. Positive delays SHALL debounce via timeout cancellation on rapid input and unmount, echo-backs of emitted values SHALL be suppressed, and manual filtering with `on_filter_change` SHALL NOT also fire `on_page_change(1)`.

#### Scenario: [EndUser] Debounced filter input cancels stale timers, suppresses echo-backs, and notifies atomically

- **WHEN** a user types rapidly into a `manual_filtering=True` `DataTable` with `filter_debounce_ms=200`, `external_filter_signal`, `on_filter_change`, and `on_page_change`, unmounts during a pending timer, receives a matching echo-back vs programmatic filter update, or passes `True`/`-1` as `filter_debounce_ms`
- **THEN** only the final value SHALL emit after `200` ms without firing `on_page_change(1)`, unmounting SHALL cancel pending timers, matching echo-backs SHALL NOT overwrite draft text or reset state, programmatic external updates SHALL sync draft text and cancel pending timers, and `True`/`-1` SHALL raise `TypeError`/`ValueError`
