# Design: Controlled and Manual Mode for DataTable

## Decisions

### 1. Debounce Timer via `TRANSITION_PORT_KEY`

- `filter_debounce_ms > 0` uses `TRANSITION_PORT_KEY` (`TransitionPort.schedule_timeout`), matching `use_toast()`.
- Rationale: `BrowserTransitionPort` maps directly to `window.setTimeout` / `clearTimeout` with proper Pyodide proxy disposal, while `FakeTransitionPort.advance_time(ms)` gives deterministic virtual-clock unit testing. `FakeAsyncSchedulerPort` has no virtual clock.
- When `TRANSITION_PORT_KEY` is unavailable or `enabled` is `False` (such as SSR), filter commits run immediately so server/unscheduled callers stay deterministic.
- Pending timers are cancelled on each new keystroke, on external programmatic filter updates, and inside component teardown (`_destroy_consumers()`).

### 2. Preventing Pre-Write of Controlled `page` in `HeadlessPagination`

- `HeadlessPagination._go_to()` writes `external_signal.value = clamped` before invoking `on_page_change(clamped)`.
- When `DataTable` receives both an external `SignalBase` `page` and a callable `on_page_change`, it passes a read-only `Computed` (`pagination_page_computed`) to `HeadlessPagination` instead of the caller's signal.
- Clicking a page button therefore delegates solely to `on_page_change(new_page)` without mutating the caller's signal beforehand, supporting `ReadonlySignal` / `Computed` pages and parent guards (`if new_page != page.value:`).
- Selection resets when the parent commits the updated `page` (via `external_page_signal.on_after_updating`).

### 3. Controlled & Manual Sorting

- Effective sort state resolves `(sort_by, sort_direction)` when provided, otherwise internal sort state.
- `_cycle_sort()` computes `(next_key, next_dir)` from the effective sort state rather than stale internal state.
- Under `manual_sorting=True`, local `sorted()` is bypassed and `aria-sort` reflects the effective sort state.
- When `on_sort_change` is provided alongside controlled sort props or `manual_sorting=True`, `DataTable` invokes `on_sort_change(next_key, next_dir)` without pre-writing internal state or external signals.

### 4. Draft Filter Separation, Echo-Back Suppression, and Atomic Notification

- The search `<input>` binds to a local `draft_filter` signal (with a `DomNodeRef` sync for programmatic external resets), keeping keystrokes responsive without mutating `external_filter_signal` before debounce completes.
- A bounded FIFO queue (`emitted_filters`, capped at 32 entries) suppresses in-order and out-of-order async echo-backs inside `external_filter_signal.on_after_updating` when the parent writes back values recently emitted by the table; genuinely external updates clear the queue, and failed legacy two-way writes roll back their queued entry.
- Under `manual_filtering=True` with `on_filter_change`, committing a filter emits `on_filter_change(new_query)` only and does not fire `on_page_change(1)` so the parent can update query text and reset to page 1 in a single atomic query. Internal (uncontrolled) page resets to `1` immediately.
- `filter_debounce_ms` validates strictly at setup: `None` normalizes to `0`, `bool` or non-`int` raises `TypeError`, negative integers raise `ValueError`.

### 5. Page-Local Selection Indexing Under `manual_pagination=True`

- When `manual_pagination=True` and `row_key is None`, row keys default to 0-based page-local `position` instead of `offset + position`.
- Both `DataTable` and `FlowUI.data_table(selection="single" | "multi")` therefore resolve selected rows accurately on page 2 and beyond without slicing. Explicit stable `row_key` remains recommended for production tables.

### 6. Explicit `loading` and `fetching` SWR Composition

- Effective `loading` and `fetching` OR explicit props with `QueryResult`-derived flags.
- When `loading=False` and `fetching=True`, existing rows stay mounted while the root exposes `data-fetching="true"`, `aria-busy="true"`, and the `"Updating…"` status indicator, matching `QueryResult` SWR semantics for separated `PageResult(rows, total_rows)` state.

### 7. `on_export` Override and `FlowUI.data_table()` Typing Parity

- When `on_export` is callable, clicking Export invokes `on_export()` instead of generating in-memory CSV.
- All three `FlowUI.data_table()` `@overload`s (`selection=None`, `"single"`, `"multi"`) and the implementation accept `filter_query` plus all 14 controlled-mode arguments with zero `# type: ignore` suppressions.
