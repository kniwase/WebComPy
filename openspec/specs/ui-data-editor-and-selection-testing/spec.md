# ui-data-editor-and-selection-testing Specification

## Purpose

Verification specification for `ui-data-editor-and-selection`: maps `REQ-UIEDIT-001` through `REQ-UIEDIT-018` 1-to-1 to deterministic tier-1 tests plus `TEST-UIEDIT-FLOW-001` (`tier-2`) for real-browser `MenuButton` capture-phase, `Escape` isolation, nested-click containment, and keyboard activation.

## Requirements

### Requirement: DataEditor inline cell editing verification [TEST-UIEDIT-001]

- **Traces**: `REQ-UIEDIT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `EditorColumnConfig` editors, `editable=True`/`False`, invalid number inputs (`bool`, non-finite, unparseable, `""`), `<td>` `data-state="invalid"`
- **Pass-Criteria**: SHALL hold: default `editable=True`; `editable=False` refuses edits; invalid inputs set `<td>` `data-state="invalid"` (omitted valid); `""` commits only if `default_value=None`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `DataEditor` edits `text`, `number`, `bool`, and `select` cells with omitted `editable` versus `editable=False` (including a `ColumnConfig` dataclass instance in `columns`), and enters `"NaN"`, `"Inf"`, `"-Inf"`, `"abc"`, `True`, or `""` (omitted versus explicit `default_value=None`)
- **THEN** `editable` defaults (including `ColumnConfig` dataclass instances coerced as editable `"text"` columns), read-only guard, invalid `<td>` `data-state="invalid"` (omitted from the DOM when valid) without committing or invoking `on_change`, and explicit-`None` commit SHALL hold

### Requirement: DataEditor data sources, QueryResult states, and column inference verification [TEST-UIEDIT-011]

- **Traces**: `REQ-UIEDIT-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `None`, root `data-state`, Retry, `columns=None`/`[]`, dirty refetch (`None`/dup/transient), `reset_token` loading/error vs ready
- **Pass-Criteria**: SHALL hold: `None` empty; `error`>`is_loading`>empty>`ready` (defers check while errored/loading); dirty kept; `reset_token` clears loading/error w/o validate, else reverts/re-baselines.

#### Scenario: Traced requirement 011 holds

- **WHEN** `DataEditor` renders direct `None`, `Signal(None)`, `field.value=None`, `Mapping`/`@dataclass`/`.to_dict()` rows with `columns=None` (changed keys on clean `QueryResult` or external `Signal`/`Field`, or dirty `QueryResult` then ready `reset_token` bump) versus `[]`, static `Sequence` rows, `QueryResult[R]` (initial, initial `error` or `is_loading=True`+invalid `data`, `is_loading` `True -> False` while `error` stays non-`None`, clean refetch, `error`+stale, `is_fetching`, `is_stale`, Retry, dirty refetch incl. valid `qr.data -> None` and dup `row_key`s, inline edit), and bumps `reset_token` during loading/error (deferred invalid `qr.data`) and while dirty and ready (for `QueryResult`, static `Sequence`, and `SignalBase`/`Field`)
- **THEN** empty `None` variants, root `data-state` (deferring `data` validation whenever `error` is non-`None` or `is_loading` is `True`, incl. when loading finishes while `error` stays non-`None`), `data-fetching`/`data-stale` on ready roots (omitted when inactive or non-ready), Retry scheduling `refetch()`, union re-inference on clean updates, external `Signal`/`Field` replacements, and ready `reset_token` bumps (`[]` zero cols), read-only `QueryResult.data`, dirty preservation (incl. valid `qr.data -> None`, transient `qr.error`/`qr.is_loading`, and dup `row_key`s), `reset_token` during loading/error clearing rows, baseline, and inferred `columns` to `[]` without validating deferred `qr.data` (re-evaluating once loading and error states both clear), and ready `reset_token` revert (`QueryResult`/copied static `Sequence`)/re-baseline (`SignalBase`/`Field`) SHALL hold

### Requirement: DataEditor dynamic rows and invalid-row cleanup verification [TEST-UIEDIT-002]

- **Traces**: `REQ-UIEDIT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `"fixed"`/`"dynamic"`, empty-grid Add-row vs loading/error, empty-effective-cols `{}` vs configured defaults on `[]`, 2-row delete
- **Pass-Criteria**: SHALL hold: `"fixed"` omits controls; `"dynamic"` shows Add-row empty (not loading/error); empty `[]`+`columns=None` or `columns=[]` adds `{}` (configured cols populate defaults even on `[]`); delete clears row/form errors.

#### Scenario: Traced requirement 002 holds

- **WHEN** `DataEditor` (`num_rows="dynamic"`) renders empty (Add-row visible) versus loading/error (omitted), adds rows on empty `[]` with `columns=None`, with `columns=[]`, and on empty `[]` or populated rows with configured columns, puts invalid cells on two rows (deleting first then second), and renders `"fixed"`
- **THEN** fixed-mode omission, empty-grid Add-row visibility vs loading/error omission, empty-effective-column `{}` row init (empty `[]` with `columns=None`, or `columns=[]`), configured defaults (including on an empty `[]` grid), and form error persistence until zero invalid rows remain SHALL hold

### Requirement: DataEditor typed number parsing and SelectOption default verification [TEST-UIEDIT-015]

- **Traces**: `REQ-UIEDIT-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `int`/`float` precedence (`default_value=0` vs `float` `1.5`), added `0`, decimals/exponents, explicit `default_value=None`, missing `SelectOption` `"value"`
- **Pass-Criteria**: SHALL hold: baseline/initial precedes `default_value`; `"7.0"`/`"1e2"`→`float`; `""`→`None` only if `default_value=None`; missing `"value"`→`""` and absent/empty `"label"`→`value`.

#### Scenario: Traced requirement 015 holds

- **WHEN** `DataEditor` parses `"7"`, `"7.0"`, and `"1e2"` across baseline non-`bool` `int`, `float` `1.5` (with `default_value=0`), fallback `default_value=0`, and added-row `0` cells, enters `""` with omitted vs explicit `default_value=None`, and handles `SelectOption` missing `"value"` (absent/empty `"label"`)
- **THEN** exact `int`/`float` precedence, `"7.0"`/`"1e2"`→`float`, `""` committing `None` only when `default_value=None` is explicit, and missing `"value"`→`""` (absent/empty `"label"` falling back to `value`) SHALL hold

### Requirement: DataEditor fresh callback copies and on_diff schema verification [TEST-UIEDIT-016]

- **Traces**: `REQ-UIEDIT-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DataEditor` `on_change`/`on_diff` copy mutation isolation, pinned `row_key`, monotonic non-resetting `"new-N"`, changed-only `edited`, added/edited delete
- **Pass-Criteria**: SHALL hold: independent fresh copies leave `Signal`/`Field`/read-only sources unmutated; pinned keys; monotonic `"new-N"`; changed-only `edited` w/ revert drop; added excluded from `edited`/`deleted`.

#### Scenario: Traced requirement 016 holds

- **WHEN** `DataEditor` adds/edits/reverts/resets/adds-again/deletes with `row_key="id"` and existing `"new-0"` (editing `"id"`, editing/deleting added row, deleting edited existing row) and mutates received `on_change`/`on_diff` payloads (incl. read-only `SignalBase`/`QueryResult.data`)
- **THEN** independent fresh copies leaving `Signal`/`Field` and read-only sources unmutated, pinned baseline keys, monotonic non-resetting `"new-1"`/`"new-2"` keys, changed-only `edited` with revert drop, added-row omission from `edited`/`deleted`, and edited-row delete moving to `deleted` SHALL hold

### Requirement: Pills multi mode fresh on_change copy verification [TEST-UIEDIT-017]

- **Traces**: `REQ-UIEDIT-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Pills` `"multi"` `on_change` callback mutating received `list[T]` on writable `Signal` and `Field` bindings
- **Pass-Criteria**: SHALL hold: mutating the `list[T]` passed to `Pills` `"multi"` `on_change` leaves `Signal.value` and `Field.value` unmutated.

#### Scenario: Traced requirement 017 holds

- **WHEN** `Pills` (`selection_mode="multi"`) toggles pills on writable `Signal` and `Field` bindings and mutates the `list[T]` received in `on_change`
- **THEN** `Signal.value` and `Field.value` SHALL remain unmutated

### Requirement: DataEditor dirty sync and coalesced empty on_diff across ParameterForm and resync verification [TEST-UIEDIT-012]

- **Traces**: `REQ-UIEDIT-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Field` `dirty=True`, invalid Apply block, sibling-dirty Apply, delete+re-add identical Reset, invalid-only manual revert, coalesced empty `on_diff`, clean Reset
- **Pass-Criteria**: SHALL hold: edits/add/delete set `dirty=True`; invalid blocks Apply; invalid-only manual revert emits zero `on_diff`/`on_change`; non-empty→empty clears emit one empty `on_diff` (no `on_change`).

#### Scenario: Traced requirement 012 holds

- **WHEN** a `DataEditor` bound to `Field` in `controller.drafts[key]` receives a valid-only edit then Apply, a sibling-dirty Apply (`draft.value == committed.value` with pending diffs while another field keeps `controller.dirty.value == True`), a delete-and-re-add-identical-values edit then Reset, an invalid-only edit then manual revert to baseline, an invalid-only edit then Reset, two invalid edits fixing the first to a valid changed value then Apply, fixes the second so `dirty == True` then Apply, clean Reset, dirty edit then Reset, and dirty edits with `reset_token` bump and external `value` replacement
- **THEN** `field.dirty.value = True` on all edits/add/delete, valid-only and sibling-dirty Apply re-baselining with one empty `on_diff`, delete-and-re-add-identical-values Reset clearing diffs with one empty `on_diff`, invalid-only manual revert clearing error with zero `on_diff` and zero `on_change`, Apply blocking while invalid remains, single valid commit with one empty `on_diff`, zero redundant emits on clean Reset, single coalesced empty `on_diff` per non-empty-to-empty Reset/bump/replace without `on_change`, `reset_token` bump in `Field` mode intentionally leaving `field.dirty` untouched, and cleared errors SHALL hold

### Requirement: DataEditor row_key validation and fail-closed re-baseline verification [TEST-UIEDIT-014]

- **Traces**: `REQ-UIEDIT-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; duplicate/missing/`None`/unhashable/failing `row_key`; init `ValueError`; live re-baselines (Apply, ready `reset_token`, clean `QR`, `Signal`/`Field`); validator block
- **Pass-Criteria**: SHALL hold: bad init `row_key` `ValueError`; live re-baseline failure clears diffs/errors/inferred `columns` and resets rows/baseline to `[]` (`"empty"`, 1 empty `on_diff`) before `REQ-REACT-019`.

#### Scenario: Traced requirement 014 holds

- **WHEN** `DataEditor` initializes with duplicate, missing, `{"id": None}`, unhashable, or failing-callable (`KeyError`/`AttributeError`/`TypeError`) `row_key` values, runs with a caller `Field` validator blocking duplicate Apply under `num_rows="dynamic"`, and runs duplicate/invalid keys on every live re-baseline — unvalidated post-Apply, ready `reset_token`, clean ready `QueryResult.data` (incl. after `qr.error` clears `non-None -> None`), and any external `Signal`/`Field` replacement (clean or dirty) — while staged diffs or invalid cells exist
- **THEN** initial invalid keys SHALL raise `ValueError` synchronously, the caller validator SHALL block invalid Apply before commit, and live re-baseline failures SHALL clear staged diffs, invalid cell entries, and bound `Field` parse errors and reset inferred `columns` (when `columns=None`), staged rows, and baseline snapshot to `[]` (root `data-state="empty"`, emitting one empty `on_diff` without `on_change` on non-empty→empty) before reporting `ValueError` via `REQ-REACT-019`

### Requirement: Pills single/multi selection and keyboard verification [TEST-UIEDIT-003]

- **Traces**: `REQ-UIEDIT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `PillOption` (`0`/`""`), `"single"`/`clearable`, disabled attrs, roving `tabindex`, `aria-required`, `"multi"` `None`→`[]`/copy, `preventDefault()`, `Field`
- **Pass-Criteria**: SHALL hold: defaults; `0`/`""`; disabled=`disabled`+`aria-disabled`; `aria-required` single-only; `preventDefault()`; `"multi"` fresh copy; `Field` gates.

#### Scenario: Traced requirement 003 holds

- **WHEN** `Pills` runs `PillOption` options (incl. falsy `0` and `""` option/selected values) in default `"single"` (`clearable=True`/`False`) and `"multi"` (including `value=None`) with disabled/all-disabled items, group `disabled=True`, `required=True`, `ArrowRight`/`ArrowLeft`/`Home`/`End`/`Space`/`Enter` (with click synthesis), and `FormField`
- **THEN** defaults, falsy `0`/`""` selection, ARIA roles, disabled option `<button>`s (and all option `<button>`s when group-level `disabled` is `True`) emitting both native `disabled` and `aria-disabled="true"` (omitted from the DOM when enabled), `aria-required="true"` in `"single"` only and omitted from the DOM in `"multi"` (no native `name`/`required` in either mode), roving `tabindex`, `defaultPrevented` single-toggle, `clearable` clear/retain, `None`→`[]`, focus-only `"multi"`, skipping, disabled no-ops, and invalid gating SHALL hold

### Requirement: TimeInput and DateTimeInput ISO validation verification [TEST-UIEDIT-004]

- **Traces**: `REQ-UIEDIT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `str|None`, `name`/`disabled`/`required`, `step` (`Signal(None)`), ASCII ISO, reactive `min`/`max`, `badInput`, clear, raw/`Field`
- **Pass-Criteria**: SHALL hold: no `:00`; attrs/`step=1` forward (`Signal(None)` omits); bad/non-`str`/tz `min`/`max` omit; invalid stays; clear; raw/`Field` states.

#### Scenario: Traced requirement 004 holds

- **WHEN** `TimeInput`/`DateTimeInput` receive `"09:30"`, `"09:30:15"`, `"09:30\n"`, `"０９:３０"`, `"25:00"`, `"12:30Z"`, `"2026-02-30T10:00"`, `"2026-02-10 10:00"`, `badInput`, `name`/`disabled`/`required`, `step=1`, `step=Signal(None)`, non-`str` `min=datetime.time(9, 0)`, reactive `Signal` `min`/`max` becoming tz-aware, below-`min`/above-`max`, clear, and `value=None` plus `on_change`
- **THEN** precision preservation, `name`/`disabled`/`required` and `step=1` forwarding with `Signal(None)` omission from the DOM, strict ASCII rejection, valid external update (clearing bound `Field` error so `field.invalid` is `False`)/Reset clearing active invalid draft, dynamic non-`str`/invalid/tz-aware `min`/`max` DOM omission, Option-C retention, `value=None` plus `on_change` binding, clear `None`, and raw/`Field` invalid states SHALL hold

### Requirement: Feedback rating variants and toggle verification [TEST-UIEDIT-005]

- **Traces**: `REQ-UIEDIT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; 3 variants, falsy `0`, `aria-label`, `required`, group `disabled` attrs, native `Space`/`Enter`, arrows/`Home`/`End`, `clearable`, reactive `disabled`, `Field`
- **Pass-Criteria**: SHALL hold: falsy `0`; `aria-label`; `aria-required`; group `disabled`=`disabled`+`aria-disabled` on all items; native `Space`/`Enter`; arrows/`Home`/`End`; `clearable`; `Field` gates.

#### Scenario: Traced requirement 005 holds

- **WHEN** `Feedback` renders variants selecting falsy `0` (`"thumbs"`/`"faces"`) and positive ratings, native `Space`/`Enter`, wraps with arrows, jumps with `Home`/`End`, re-clicks under `clearable=True`/`False`, receives clicks/keys when group-level `disabled` (`bool` or `Signal[bool]`) is `True`, sets `required=True`, binds `value=None`, and triggers invalid `Field`
- **THEN** falsy `0` selection, all option `<button>`s emitting both native `disabled` and `aria-disabled="true"` when group-level `disabled` is `True` (omitted from the DOM when enabled), `aria-required="true"` (omitted from the DOM when absent/false) without native `name`/`required`, ARIA labels, wrap and selection+focus jumps, clearable behavior, disabled guard, `value=None`, and `Field` gating SHALL hold

### Requirement: LinkButton anchor attributes and external safety verification [TEST-UIEDIT-006]

- **Traces**: `REQ-UIEDIT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `default` slot, schemes, reactive `Signal`, `external`/`target="_BLANK"`, `rel` dedup, `disabled` (`href`/`target`/`rel`), `aria-disabled`
- **Pass-Criteria**: SHALL hold: `default` slot; `target="_blank"`; lowercase `rel` dedup; valid omits `role`/`aria-disabled`; disabled omits `href`/`target`/`rel` w/ `role="link"`+`aria-disabled`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `LinkButton` renders `default` slot content as external (`rel="nofollow NOOPENER"`, `target="_self"`), explicit `target="_BLANK"`, reactive `Signal[str]` `href`, and `Signal[bool]` `disabled` `external=True` receiving unsafe `href` then re-enabling
- **THEN** `default` slot content, `target="_blank"` override, lowercase deduplicated merged `rel`, omitted `role`, `aria-disabled`, and absent `target`/`rel` when enabled with valid `href`, reactive URL update, and disabled `href`/`target`/`rel` omission from the DOM with `role="link"` and `aria-disabled="true"` (restoring `target`/`rel` on re-enable while keeping `href` omitted and `role="link"` present until valid) SHALL hold

### Requirement: MenuButton Teleported overlay and ARIA verification [TEST-UIEDIT-007]

- **Traces**: `REQ-UIEDIT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; defaults, root/trigger/menu `data-state`, ARIA, trigger `disabled`, `tabindex="-1"`, `id`/`aria_label`, `aria-controls`, empty/all-disabled, `on_select`, SSR
- **Pass-Criteria**: SHALL hold: defaults; root/trigger/menu `data-state`; ARIA; trigger `disabled`; `tabindex="-1"`; unique `aria-controls`; empty closed; item no `disabled`; refocus+close+`on_select`; no SSR styles.

#### Scenario: Traced requirement 007 holds

- **WHEN** two `MenuButton`s (`label`, `trigger` slot, or both omitted with `aria_label`, `id`/`aria_label`, default/explicit `placement`/`align`, enabled and disabled trigger) open via click, activate an enabled item, click a disabled item, attempt all-disabled/empty open, and render SSR/`"none"`
- **THEN** defaults, `data-state="open"|"closed"` on root `<div>`, trigger `<button>`, and menu `<ul>`, empty trigger when both `label` and `trigger` slot are omitted, `aria-haspopup="menu"`, `aria-expanded`, trigger native `disabled` (omitted from the DOM when enabled, no `aria-disabled`), `type="button"`, `menuitem` `tabindex="-1"`, distinct per-instance hydration-stable menu `id`s (explicit non-empty `id` deriving `menu_id = f"{id}-menu"`), open-only `aria-controls`, initial focus, empty closed / all-disabled unfocused, disabled-item `aria-disabled="true"` (no native `disabled`) open no-op, refocus+close+single `on_select`, and zero inline anchor styles in SSR/`"none"` SHALL hold

### Requirement: MenuButton keyboard Escape, outside-click containment, and disabled lifecycle verification [TEST-UIEDIT-013]

- **Traces**: `REQ-UIEDIT-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; enabled/natively disabled `Enter`/`Space`, arrows/`Home`/`End`, open/closed `Escape`, nested slot click, handoff, `disabled`, unmount
- **Pass-Criteria**: SHALL hold: enabled `preventDefault()`, disabled skips; open `Escape` stops prop; nested trigger toggles once; menu padding/disabled item stays open; outside/handoff closes; teardown.

#### Scenario: Traced requirement 013 holds

- **WHEN** `MenuButton` runs `Enter`/`Space` on enabled versus natively disabled trigger and enabled `menuitem`, wrapping `ArrowDown`/`ArrowUp`/`Home`/`End`, `Escape` on closed trigger versus open trigger/focused item/unfocused all-disabled menu, clicks on a nested `<span>` inside the open `trigger` slot, inside a disabled `menuitem`/menu padding, versus outside, sibling handoff, reactive `disabled: Signal[bool]` `False -> True` while open, and unmount
- **THEN** enabled `preventDefault()` single toggle/activation, natively disabled trigger returning without `preventDefault()`, enabled-only arrow wrapping, open `Escape` refocus and `stopPropagation()` (with `capture=True` registration asserted in unit tests; real capture-before-bubble proven in `TEST-UIEDIT-FLOW-001`), closed-trigger `Escape` propagation (not stopped), nested open `trigger` `<span>` skipping outside-click closure and toggling `open -> closed` once (direct outside-click listener not closing), disabled `menuitem`/menu padding click staying open, outside/handoff close, auto-close without stealing focus, and listener teardown SHALL hold

### Requirement: MenuButton real-browser capture-phase and keyboard activation verification [TEST-UIEDIT-FLOW-001]

- **Traces**: `REQ-UIEDIT-007`, `REQ-UIEDIT-013`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real Pyodide capture outside/nested click, own/sibling trigger, open/closed `Escape` isolation, same-class IDs, `Enter`/`Space`
- **Pass-Criteria**: SHALL hold in browser: nested trigger toggles once; menu padding/disabled stays open; outside closes; handoff max one; open `Escape` isolates; closed propagates; unique IDs.

#### Scenario: Traced real-browser MenuButton flow holds

- **WHEN** Pyodide dispatches nested `<span>` clicks inside an open `trigger` slot, clicks inside a disabled `menuitem`/menu padding, outside clicks, own-trigger clicks, sibling-trigger clicks, `Escape` (on `document.body` or focused element, incl. unfocused all-disabled menu when open and closed trigger inside an enclosing bubble-phase `document` `Escape` listener), and `Enter`/`Space` events on two `MenuButton` instances
- **THEN** open counts, distinct `aria-controls`/menu `id`s, nested open `trigger` single-toggle (`open -> closed` without close-then-reopen race), disabled `menuitem`/menu padding staying open, handoff state, open enclosing-overlay `Escape` isolation, closed-trigger `Escape` propagation, and single-toggle behavior SHALL match expectations exactly

### Requirement: DataEditor and selection cls hooks and three-namespace parity verification [TEST-UIEDIT-008]

- **Traces**: `REQ-UIEDIT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; all `cls_*`, `class_name` `TypeError`, `headless-*`/`webcompy-*` tags (incl. `date-time-input`), 3-ns parity
- **Pass-Criteria**: SHALL hold: 7 append `cls`/`cls_*`, reject `class_name`, exact tags, 3-ns parity (`ui.X is ui.components.X`, `*Props`), `EditorColumnConfig`/`PillOption`/`MenuItem`.

#### Scenario: Traced requirement 008 holds

- **WHEN** 7 components run all per-component `cls`/`cls_*`/`class_name` checks and components, `*Props`, `EditorColumnConfig`, `PillOption`, and `MenuItem` import from all 3 namespaces
- **THEN** class ordering, `TypeError`, `headless-*`/`webcompy-*` tags (incl. `headless-date-time-input`/`webcompy-date-time-input`), `*Props` relation, and `EditorColumnConfig` (`total=False`)/`PillOption` (`total=True`)/`MenuItem` (`total=True`) identity SHALL hold

### Requirement: DataEditor and selection invalid argument and dual-binding verification [TEST-UIEDIT-009]

- **Traces**: `REQ-UIEDIT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DataEditor` data/`columns`/`row_key`/select, `Pills` entries/`value`, `MenuButton` `items`, temporal types/ISO, ro `SignalBase`, dual bind
- **Pass-Criteria**: SHALL hold: bad types `TypeError`; bad options/enums/fields/ISO `ValueError`; live clears before `REQ-REACT-019`; dual/bare/ro (except `DataEditor`) `WebComPyException`.

#### Scenario: DataEditor invalid inputs and QueryResult deferral hold

- **WHEN** invalid `DataEditor` `value` (`"abc"`, `b"x"`, `bytearray(b"x")`, `memoryview(b"x")`, `{"a": 1}`, `[1, 2, 3]`, `Signal("abc")`), `field.value`, `QueryResult.data` (with `error=None`/`is_loading=False`, non-`None` `error`, or `is_loading=True`, plus live invalid updates while staged diffs or invalid cells exist, `error` clearing `non-None -> None`, and `is_loading` flipping `True -> False` with `error=None`), bad `columns` (`123`, `"abc"`, `[123]`), non-`None`/non-`str`/non-callable `row_key=123`, bad `num_rows`/`editor_type`/select `options` (missing, empty, non-`Sequence`, bare `str`/`bytes`/`bytearray`/`memoryview`, or non-`Mapping`/non-`str` entry `[123]`) run
- **THEN** exact `TypeError` and `ValueError` rejections SHALL hold (`QueryResult` deferring `data` check while `error` non-`None` or `is_loading` `True`; live invalid `DataEditor` payloads clearing staged diffs, invalid cells, bound `Field` errors, and inferred `columns` when `columns=None`, and resetting rows and baseline snapshot to `[]` with `data-state="empty"`, emitting one empty `on_diff` without `on_change` if non-empty→empty, before `REQ-REACT-019`)

#### Scenario: Temporal non-str and invalid programmatic ISO rejections hold

- **WHEN** `TimeInput`/`DateTimeInput` receive `datetime.time(9, 30)` / `datetime.datetime(2026, 1, 1)` or programmatic invalid ISO `str` (`""`, `"25:00"`, `"12:30Z"`, `"2026-02-30T10:00"`; initial or live `Signal`/`field.value` while draft `"99:99"` is active) vs valid out-of-bounds ISO
- **THEN** non-`str` `TypeError` and invalid ISO `ValueError` rejections SHALL hold (live updates clearing draft `"99:99"`, bound `Field` parse error, and displaying `""` before `REQ-REACT-019`, while valid out-of-bounds ISO strings are allowed)

#### Scenario: Pills, Feedback, and MenuButton invalid option and enum rejections hold

- **WHEN** `Pills` (`options=[]`/`123`/bare `str`/`bytes`/`bytearray`/`memoryview`, malformed entries `[123]`/`[{"value": 1}]`/`[{"label": "A"}]`/`[{"value": 1, "label": 2}]`, `selection_mode="x"`, `"multi"` `value="abc"`/`Signal("abc")`/`123` initial or live `Signal`), `Feedback` (`variant="x"`), and `MenuButton` (`placement="x"`/`align="x"`/`positioning="x"` or malformed `items`: `"abc"`, `123`, `[123]`, missing/non-`str` `"label"`, missing/non-callable `"on_select"`) run
- **THEN** exact `TypeError` and `ValueError` rejections SHALL hold (live invalid `Pills` `"multi"` writing `[]` to an internal validated selection signal without mutating caller's producer `Signal` before `REQ-REACT-019`)

#### Scenario: Dual-binding, bare on_change, and read-only SignalBase rejections hold

- **WHEN** non-writable `SignalBase` (`Computed`/`ReadonlySignal`/`ReactiveList`) passes to `DataEditor` vs `Pills`/`TimeInput`/`DateTimeInput`/`Feedback`, and 5-control dual `field`+`value` (incl. `value=None`) or bare `on_change` run
- **THEN** non-writable `SignalBase` SHALL stage read-only on `DataEditor` and raise `WebComPyException` on the other 4 controls, and dual bindings or bare `on_change` SHALL raise `WebComPyException`

### Requirement: LinkButton initial and reactive URL allowlist verification [TEST-UIEDIT-010]

- **Traces**: `REQ-UIEDIT-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; space URLs, omitted/`None`, non-`str`, C0/DEL, leading space, bad scheme/`netloc`, raw/stripped `\`, reactive bad/non-`str`
- **Pass-Criteria**: SHALL hold: space URLs intact; omitted/`None`, non-`str`, C0/DEL, lead-space, raw/stripped `\`, no-`netloc`, bad initial `ValueError`; reactive omits `href` via `REQ-REACT-019`.

#### Scenario: Traced requirement 010 holds

- **WHEN** `LinkButton` renders `"mailto:a@b.com?subject=hi there"` and `"https://example.com/my page"`, omits `href` or passes `href=None`, initializes with `""`, `" https://example.com"`, `"//evil.example"`, `r" /\evil.example/x"`, `r"/ \evil.example/x"`, `r" \evil.example/x"`, `r"\evil.example"`, `r"\\evil.example"`, `r"/\evil.example"`, `r"\/evil.example"`, `"ht tp://example.com"`, `"java script:1"`, `"http:foo"`, `"http://"`, `"http: //evil.com"`, `"https: //evil.com"`, `"http:/ /evil.com"`, `"https:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`, `"java\tscript:1"`, `"/a\x00b"`, `"https://example.com/a\nb"`, `"\x7fjavascript:1"`, `"javascript:1"`, `"blob:x"`, non-`str` `123`, or unsafe `Signal` (incl. `disabled=True`), and updates a valid `Signal` to `"javascript:1"` or `None` (enabled and disabled)
- **THEN** valid spaces SHALL stay intact, omitted/`None`, non-`str`, leading ASCII space `" https://example.com"`, raw/space-stripped prefix bypasses, authority-less/space-split/whitespace-authority `http(s)` (`"http:foo"`, `"http://"`, `"http: //evil.com"`, `"http:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`), raw C0/DEL, `"ht tp://example.com"`, `"javascript:1"`, and initial invalid URLs SHALL raise `ValueError`, and reactive unsafe or non-`str` updates SHALL omit `href` (keeping `role="link"`) and report `ValueError` via the reactive error pipeline

### Requirement: DataEditor scientific tabular adapter verification [TEST-UIEDIT-018]

- **Traces**: `REQ-UIEDIT-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pandas/polars/PyArrow/`ArrowTableBytes`, 0-row dynamic add & static reset schema preservation, `{"a": []}` empty state, `max_rows`, live `ValueError` fail-closed, `on_change` `list[dict]`
- **Pass-Criteria**: SHALL hold: supported inputs normalize and emit `list[dict[str, Any]]`; 0-row schemas survive headers, dynamic add, and reset; `{"a": []}` is `"empty"`; live `TypeError`/`ValueError` clears before raising.

#### Scenario: Traced requirement 018 holds

- **WHEN** `DataEditor` renders scientific inputs, 0-row frames with dynamic add and `reset_token`, `{"a": []}`/`ArrowTableBytes` `QueryResult`s, `max_rows`, and live `ValueError` updates
- **THEN** normalized rows, `list[dict[str, Any]]` callbacks, schema retention, empty state, caps, and fail-closed clearing SHALL hold
