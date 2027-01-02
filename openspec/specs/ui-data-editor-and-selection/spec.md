# ui-data-editor-and-selection Specification

## Purpose

Editable tabular data grid (`DataEditor`, `EditorColumnConfig`) and compact selection, temporal input, feedback, and action UI components (`Pills`, `PillOption`, `TimeInput`, `DateTimeInput`, `Feedback`, `LinkButton`, `MenuButton`, `MenuItem`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## Requirements

### Requirement: DataEditor SHALL support inline cell editing with EditorColumnConfig [REQ-UIEDIT-001]

- **Boundary**: `end-user`

`DataEditor` SHALL render inline cell editors per `EditorColumnConfig` (default editable `"text"`, `"number"`, `"bool"`, `"select"` with option items or bare labels). Read-only cells (`editable=False`) SHALL refuse edits. Invalid number input (`bool`, non-finite, unparseable, or empty `""` unless `default_value=None`) SHALL mark the cell `<td>` `data-state="invalid"` (omitted when valid) without committing.

#### Scenario: [EndUser] Editing editable, read-only, and invalid DataEditor cells updates cell states

- **WHEN** a user edits `text`, `number`, `bool`, and `select` cells with omitted `editable` versus `editable=False` (including a `ColumnConfig` dataclass instance in `columns`), and enters `"NaN"`, `"Inf"`, `"-Inf"`, `"abc"`, `True`, or `""` (omitted `default_value` versus explicit `default_value=None`)
- **THEN** omitted `editable` and `ColumnConfig` dataclass instances SHALL allow edits (as editable `"text"` columns) while `editable=False` refuses them, invalid number entries SHALL display `data-state="invalid"` on `<td>` (omitted from the DOM when valid) without committing or invoking `on_change`, and `""` SHALL clear and commit only when `default_value=None` is explicit

### Requirement: DataEditor SHALL normalize data sources, QueryResult states, and column inference [REQ-UIEDIT-011]

- **Boundary**: `api`

`DataEditor` SHALL accept `value` (`Sequence`/`SignalBase`/`QueryResult[R]`/`None`) or `field`, rendering `None` empty. Root `data-state` SHALL order `error`>`is_loading`>empty>`ready` (Retry refetches). `columns=None` SHALL infer keys on clean loads, external replaces, and ready `reset_token`. `QueryResult.data` SHALL stay read-only; dirty refetches SHALL keep drafts. `reset_token` SHALL clear to `[]` when loading/errored (no check), else revert/re-baseline.

#### Scenario: [API] DataEditor renders QueryResult states, infers columns, and handles reset_token

- **WHEN** `DataEditor` receives direct `None`, `Signal(None)`, `field.value=None`, `Mapping`/`@dataclass`/`.to_dict()` rows with `columns=None` (heterogeneous keys, later changed on clean `QueryResult`, external `Signal`/`Field` replacements, or dirty `QueryResult` followed by ready `reset_token` bump) versus `columns=[]`, static `Sequence` rows, `QueryResult[R]` (initial load, initial `error` or `is_loading=True` + invalid `data`, `is_loading` flipping `True -> False` while `error` stays non-`None`, clean refetch, `error` plus stale data, `is_fetching`, `is_stale`, Retry click, dirty refetch incl. valid `qr.data -> None` and duplicate `row_key`s, inline edit), and bumps `reset_token` during `is_loading` or `error` (with deferred invalid `qr.data`) and while dirty and ready (for `QueryResult`, static `Sequence`, and `SignalBase`/`Field`)
- **THEN** direct `None`, `Signal(None)`, and `field.value=None` SHALL render empty, root `data-state` SHALL follow `error > is_loading > empty > ready` (deferring `QueryResult.data` validation whenever `error` is non-`None` or `is_loading` is `True`, including when `is_loading` finishes while `error` stays non-`None`), `data-fetching`/`data-stale` SHALL render on ready roots when active (omitted from the DOM when inactive and on all non-ready roots incl. `"loading"`, `"error"`, and `"empty"`), Retry SHALL schedule `refetch()`, `columns=None` SHALL infer the insertion-order key union (`[]` rendering zero data columns) and re-infer on clean `QueryResult` loads, any external `Signal`/`Field` replacement, and ready `reset_token` bumps, `QueryResult.data` SHALL NOT be mutated by edits, dirty refetches (incl. valid `qr.data -> None`, transient `qr.error`/`qr.is_loading`, and duplicate `row_key`s) SHALL keep local drafts, and `reset_token` bump during `is_loading`/`error` SHALL clear drafts and reset rows, baseline, and inferred `columns` (when `columns=None`) to `[]` without validating deferred `qr.data` (re-evaluating once loading and error states both clear), while ready `reset_token` bumps SHALL revert to current `QueryResult.data` or copied static `Sequence` and re-baseline `SignalBase`/`Field` sources to their current value without overwriting

### Requirement: DataEditor SHALL provide dynamic row insertion, deletion, and invalid-row cleanup [REQ-UIEDIT-002]

- **Boundary**: `end-user`

`num_rows` SHALL default to `"fixed"` (omitting add/delete controls). `"dynamic"` SHALL show add/delete controls (Add-row visible when empty, omitted while loading/errored); added rows SHALL initialize as `{}` when effective columns are empty (`[]` with `columns=None`, or `columns=[]`), else using `default_value`, `""`, `0`, `False`, or first option. Deleting a row SHALL clear its invalid cell states (keeping form errors until zero invalid rows remain).

#### Scenario: [EndUser] Dynamic DataEditor adds default rows, deletes rows, and clears row errors

- **WHEN** `DataEditor` (`num_rows="dynamic"`) renders an empty grid (showing Add-row) versus loading/error states (omitting Add-row), adds rows on empty `[]` with `columns=None`, with `columns=[]`, and on empty `[]` or populated rows with configured columns, enters invalid cells on two rows and deletes the first then the second, and renders `"fixed"`
- **THEN** `"fixed"` SHALL omit add/delete controls, `"dynamic"` SHALL keep Add-row visible when empty (omitting it while loading/errored), adds when effective columns are empty (empty `[]` with `columns=None`, or `columns=[]`) SHALL start as `{}`, adds with configured columns (including on an empty `[]` grid) SHALL populate configured defaults, and deleting the first invalid row SHALL clear its invalid cell state while keeping form error state active until the second invalid row is deleted

### Requirement: DataEditor SHALL preserve typed number parsing and SelectOption value defaults [REQ-UIEDIT-015]

- **Boundary**: `api`

`DataEditor` `number` parsing SHALL inspect non-`None` baseline or added-row initial value first, then non-`None` `default_value`, else `float` (decimals and exponents SHALL always parse as `float`; `""` SHALL commit `None` only when `default_value=None` is explicit). `SelectOption` entries missing `"value"` SHALL default `value` to `""` (with absent or empty `"label"` falling back to `value`).

#### Scenario: [API] DataEditor typed number parsing and SelectOption missing value defaults hold

- **WHEN** `DataEditor` parses `"7"`, `"7.0"`, and `"1e2"` on baseline non-`bool` `int`, `float` (`1.5` with `default_value=0`), `default_value=0` (missing/empty baseline), and added-row `0` cells, enters `""` with omitted versus explicit `default_value=None`, and edits a `SelectOption` missing `"value"` (with absent or empty `"label"`)
- **THEN** `"7"` SHALL parse as `int(7)` on `int`-typed baseline/added-`0`/fallback-`default_value` cells and as `float(7.0)` on `float` baseline `1.5` (even with `default_value=0`), `"7.0"`/`"1e2"` SHALL always parse as `float`, `""` SHALL commit `None` only when `default_value=None` is explicit, and missing `SelectOption` `"value"` SHALL default to `""` with absent/empty `"label"` falling back to `value`

### Requirement: DataEditor SHALL emit fresh callback copies and keyed on_diff payloads [REQ-UIEDIT-016]

- **Boundary**: `api`

`DataEditor` `on_change` and `on_diff` SHALL emit independent fresh copies (leaving writable `Signal`/`Field` and read-only `SignalBase`/`QueryResult.data` unmutated). `on_diff` SHALL emit `{added, edited, deleted}` keyed by pinned baseline keys (and monotonic non-resetting disjoint `"new-N"` keys for added rows), storing changed columns only in `edited` and excluding added rows from `edited`/`deleted`.

#### Scenario: [API] DataEditor emits fresh copies and keyed on_diff payloads

- **WHEN** `DataEditor` adds, edits, reverts, resets, adds again, and deletes rows with `row_key="id"` and existing `"new-0"` (editing `"id"` on an existing row, editing and deleting an added row, and deleting a previously edited existing row) and mutates received `on_change`/`on_diff` payloads (including on writable `Signal`/`Field` and read-only `SignalBase`/`QueryResult.data`)
- **THEN** `on_change`/`on_diff` payloads SHALL be independent fresh copies leaving `Signal`/`Field` unmutated and read-only `QueryResult.data`/`SignalBase` untouched, `on_diff` SHALL pin baseline keys (even when editing `"id"`), assign monotonic non-resetting disjoint `"new-1"`/`"new-2"` keys, store changed columns only in `edited` (dropping reverted columns and empty entries), omit added-row edits/deletes from `edited`/`deleted`, and move edited-row deletes from `edited` to `deleted`

### Requirement: Pills multi mode SHALL emit fresh list copies to on_change [REQ-UIEDIT-017]

- **Boundary**: `api`

`Pills` in `selection_mode="multi"` SHALL emit an independent fresh `list[T]` copy to `on_change` separate from writable `Signal.value`/`Field.value` so caller mutation of the received list does not corrupt bound state.

#### Scenario: [API] Mutating Pills multi on_change list leaves bound state unchanged

- **WHEN** a user toggles pills in `Pills` (`selection_mode="multi"`) bound to a writable `Signal` and to a `Field` and mutates the `list[T]` passed to `on_change`
- **THEN** the mutated callback payload SHALL NOT alter `Signal.value` or `Field.value`

### Requirement: DataEditor SHALL synchronize dirty state and coalesce empty on_diff across ParameterForm and resync transitions [REQ-UIEDIT-012]

- **Boundary**: `api`

Bound to a `ParameterForm` `Field`, `DataEditor` SHALL set `field.dirty.value = True` on all edits and row add/delete; invalid cells SHALL block Apply. When Reset, valid Apply, `reset_token`, or external replacement transitions staged state non-empty to empty, `on_diff` SHALL emit one empty payload without `on_change` (already-empty emits zero). Manually fixing an invalid-only cell back to baseline SHALL clear its error with zero `on_diff` or `on_change` calls.

#### Scenario: [API] Bound DataEditor blocks invalid Apply and coalesces Reset/Apply/resync empty on_diff

- **WHEN** a `DataEditor` bound to `Field` in `controller.drafts[key]` receives a valid-only edit then Apply, a sibling-dirty Apply (where `draft.value == committed.value` with pending diffs while another form field keeps `controller.dirty.value == True`), a delete-and-re-add-identical-values edit (`draft.value == committed.value`, no parse error, non-empty diff) then Reset, an invalid-only edit then manual revert to baseline (no pending diffs), an invalid-only edit then Reset, two invalid edits then fixes the first to a valid changed value and clicks Apply, fixes the second so `controller.dirty.value == True` and clicks Apply, clicks Reset while clean, makes a dirty edit then clicks Reset, and finally makes dirty edits followed by a `reset_token` bump and an external `value` replacement
- **THEN** all cell edits (valid and invalid) and row add/delete SHALL set `field.dirty.value = True`, valid-only and sibling-dirty Apply SHALL re-baseline and emit one empty `on_diff`, delete-and-re-add-identical-values Reset SHALL clear diffs and emit one empty `on_diff`, manually fixing an invalid-only cell back to baseline SHALL clear the invalid entry and `Field` error with zero `on_diff` and zero `on_change` calls, the remaining invalid cell SHALL block Apply, valid Apply SHALL commit once and emit one empty `on_diff`, clean Reset SHALL emit zero redundant `on_diff` calls, and each non-empty-to-empty transition on Reset, `reset_token` bump (re-baselining without reverting `Field.value`, intentionally leaving `field.dirty` untouched for `ParameterFormController.apply()`/`reset()`), and external replacement SHALL emit one empty `on_diff` without firing `on_change` while clearing diffs and cell errors

### Requirement: DataEditor SHALL validate row keys synchronously and fail closed on re-baseline [REQ-UIEDIT-014]

- **Boundary**: `api`

Initial `row_key` (default: 0-based index) SHALL raise `ValueError` on duplicate, missing, `None`, unhashable, or failing (`KeyError`/`AttributeError`/`TypeError`) keys. On live re-baseline failure (post-Apply, ready `reset_token`, clean ready `QueryResult`, or `Signal`/`Field`), it SHALL clear diffs, errors, inferred `columns`, and rows/baseline to `[]` (`"empty"`; one empty `on_diff` if non-empty) before `REQ-REACT-019` `ValueError`.

#### Scenario: [API] Invalid row keys fail synchronously on init and fail closed on re-baseline

- **WHEN** `DataEditor` initializes with duplicate, missing, `{"id": None}`, unhashable, or failing-callable (`KeyError`/`AttributeError`/`TypeError`) `row_key` values, or when duplicate/invalid keys arrive on any live re-baseline — unvalidated `num_rows="dynamic"` `ParameterForm` Apply, ready `reset_token` bump, clean ready `QueryResult.data` load (incl. after `qr.error` clears `non-None -> None`), or any external `Signal`/`Field` replacement (clean or dirty) — while staged diffs or invalid cells exist
- **THEN** initial invalid keys SHALL raise `ValueError` synchronously, and live re-baseline failures SHALL clear staged diffs, invalid cell entries, bound `Field` parse errors, and inferred `columns` (when `columns=None`) and reset staged rows and baseline snapshot to `[]` (root `data-state="empty"`, emitting one empty `on_diff` without `on_change` on non-empty-to-empty transition) before reporting `ValueError` via `REQ-REACT-019` (while a caller `Field` validator blocks invalid Apply before commit)

### Requirement: Pills SHALL provide single- and multi-selection pill groups with keyboard navigation [REQ-UIEDIT-003]

- **Boundary**: `end-user`

`Pills` SHALL accept `options: Sequence[PillOption]` (supporting `0` and `""`), defaulting to `selection_mode="single"` and `clearable=True` (no native `name`/`required`). `"single"` SHALL render `radiogroup`/`radio` (`aria-checked`, roving `tabindex`, `aria-required="true"` when `required`, arrows select+focus); `"multi"` SHALL render `group`/`aria-pressed` (omitting `aria-required`, `None` as `[]`, focus-only arrows, `Space`/`Enter` toggle).

#### Scenario: [EndUser] Pills toggles single and multi selections and skips disabled items

- **WHEN** a user navigates `Pills` (including falsy option/selected values `0` and `""`) with `ArrowRight`/`ArrowLeft`/`Home`/`End` and `Space`/`Enter` (firing keydown plus click synthesis) in default `"single"` (`clearable=True`/`False`) and `"multi"` (including `value=None`) modes with disabled options, all-disabled options, group-level `disabled=True`, `required=True`, and `Field`
- **THEN** `"single"` mode SHALL render `role="radiogroup"` and `role="radio"` with `aria-checked`, roving `tabindex`, and `aria-required="true"` when `required`, while `"multi"` mode SHALL render `role="group"` with button `aria-pressed` and omit `aria-required` from the DOM (omitting native `name`/`required` in both modes), disabled option `<button>`s (and all option `<button>`s when group-level `disabled` is `True`) SHALL emit both native `disabled` and `aria-disabled="true"` (omitted from the DOM when enabled), falsy `0` and `""` values SHALL remain selectable and checked/pressed, `Space`/`Enter` SHALL call `preventDefault()` and toggle once without double-toggle, `"single"` arrows/`Home`/`End` SHALL move selection and focus while re-activating clears to `None` when `clearable=True` (`False` retains), `"multi"` SHALL treat `value=None` as `[]` with focus-only arrows/`Home`/`End`, disabled options/groups SHALL skip or no-op, and `Field` SHALL gate invalid state

### Requirement: TimeInput and DateTimeInput SHALL validate naive local ISO strings and optional bounds [REQ-UIEDIT-004]

- **Boundary**: `end-user`

`TimeInput`/`DateTimeInput` SHALL render `<input type="time">`/`<input type="datetime-local">` for naive ASCII ISO (`HH:MM[:SS]`/`YYYY-MM-DDTHH:MM[:SS]`) or `None`, forwarding `name`/`disabled`/`required`/`step` (`Signal(None)` omits). Input SHALL retain invalid draft (`badInput`) without `:00`; valid external updates/Reset clear draft. Non-`str`/invalid/tz-aware `min`/`max` SHALL be ignored and omitted.

#### Scenario: [EndUser] TimeInput and DateTimeInput reject offsets, preserve precision, and handle reactive bounds

- **WHEN** a user enters `"09:30"`, `"09:30:15"`, `"09:30\n"`, `"０９:３０"`, `"25:00"`, `"12:30Z"`, `"2026-02-30T10:00"`, `"2026-02-10 10:00"`, out-of-range below `min` and above `max` (plus `name`/`disabled`/`required`, non-`str` `min=datetime.time(9, 0)`, reactive `Signal` `min`/`max` transitioning to tz-aware, `step=1`, and `step=Signal(None)`), `badInput`, clears, and binds `value=None` plus `on_change` (raw and `Field`)
- **THEN** `"09:30"` SHALL commit without `:00`, `name`/`disabled`/`required` and `step=1` SHALL forward while `Signal(None)` omits `step` from the DOM, non-ASCII digits/offsets/bad dates/out-of-bounds/`badInput` SHALL retain draft text and set `data-state="invalid"` (raw direct; `Field` gated), valid external `Signal`/`field.value` updates (clearing any bound `Field` parse error so `field.invalid` returns `False` and `FormField` clears `data-state="invalid"`) or `ParameterForm` Reset SHALL clear active invalid draft text and display the new value, non-`str`, invalid, or tz-aware `min`/`max` (including reactive updates) SHALL be ignored and omitted from the DOM, `value=None` SHALL stay bound with `on_change`, and clear SHALL commit `None`

### Requirement: Feedback SHALL provide accessible thumbs, faces, and stars rating controls [REQ-UIEDIT-005]

- **Boundary**: `end-user`

`Feedback` SHALL offer `"thumbs"` (default; `0`/`1`), `"faces"` (`0..4`), and `"stars"` (`1..5`) via `field`, `value`, or `on_change` (explicit `value=None` stays bound), with group `disabled` and `required` (`aria-required="true"`, no native `name`/`required`). It SHALL render a `radiogroup` (`radio`, `aria-checked`, `aria-label`, `<button type="button">` `Space`/`Enter`), wrapping arrows, `Home`/`End`, `clearable=True` clear, and `FormField` gating.

#### Scenario: [EndUser] Feedback selects falsy zero, navigates by arrow keys, toggles off, and guards disabled

- **WHEN** a user selects falsy `0` (`"thumbs"` down and `"faces"` `0`) and positive ratings via click, native `Space`/`Enter`, `ArrowRight`/`ArrowLeft` wrap, and `Home`/`End` jump, re-clicks in `clearable=True`/`False` (`"stars"`), clicks/presses keys when group-level `disabled` (`bool` or `Signal[bool]`) is `True`, sets `required=True`, binds `value=None`, and triggers invalid `Field`
- **THEN** falsy `0` SHALL remain selected (`aria-checked="true"`), when group-level `disabled` is `True` all option `<button>`s SHALL emit both native `disabled` and `aria-disabled="true"` (omitted from the DOM when enabled), `required=True` SHALL emit `aria-required="true"` (omitted from the DOM when absent/false) without native `name`/`required`, `aria-label`, wrapping, and selection+focus jumps SHALL match, `clearable=True` SHALL clear (`False` retain), group-level `disabled` SHALL block all input, and `Field` SHALL gate invalid state

### Requirement: LinkButton SHALL render accessible styled anchors with external link safety [REQ-UIEDIT-006]

- **Boundary**: `end-user`

`LinkButton` SHALL render `<a>` (`default` slot) for allowlisted `href` (`REQ-UIEDIT-010`). `external=True` or `_blank` SHALL merge lowercase `"noopener noreferrer"` into `rel` (omitted if absent). `disabled` SHALL omit `href`/`target`/`rel` and set `role="link"`+`aria-disabled="true"`; unsafe reactive `href` omission SHALL set `role="link"`. Re-enable SHALL restore `target`/`rel` (unsafe `href` stays omitted).

#### Scenario: [EndUser] LinkButton merges rel tokens case-insensitively, updates reactive href, and omits href disabled

- **WHEN** `LinkButton` renders `default` slot content with an external `https://` URL, `rel="nofollow NOOPENER"`, and `target="_self"`, an explicit `target="_BLANK"` link, a reactive `Signal[str]` update, and a `Signal[bool]` `disabled` `external=True` link receiving an unsafe `href` while disabled and then toggling `disabled` to `False`
- **THEN** `default` slot content SHALL render inside `<a>`, `external=True` SHALL override to `target="_blank"`, `target="_blank"`/`target="_BLANK"` links SHALL retain `"nofollow"` plus lowercase deduplicated `"noopener noreferrer"`, enabled links with valid `href` SHALL omit `role`, `aria-disabled`, and absent `target`/`rel` from the DOM, reactive updates SHALL reflect validated URLs, disabled links SHALL omit `href`, `target`, and `rel` from the DOM with `role="link"` and `aria-disabled="true"`, and re-enabling after an unsafe reactive `href` SHALL restore `target`/`rel` while keeping `href` omitted and `role="link"` present until a valid URL arrives

### Requirement: MenuButton SHALL open an instant Teleported accessible menu [REQ-UIEDIT-007]

- **Boundary**: `end-user`

`MenuButton` SHALL emit `data-state="open"|"closed"` on root `<div>`, `<button type="button">` trigger (`aria-haspopup="menu"`, `aria-expanded`, native `disabled`, open-only `aria-controls`), and `Teleport` `role="menu"` `<ul>` (`tabindex="-1"` `menuitem` buttons; `"bottom"`/`"start"`/`"anchor"`). Disabled items use `aria-disabled="true"` (no `disabled`). Empty stays closed; activation refocuses, closes, and runs once; SSR/`"none"` omits styles.

#### Scenario: [EndUser] MenuButton opens Teleported menu with ARIA linkage and activates items once

- **WHEN** two `MenuButton`s (`label`, `trigger` slot, or both omitted with `aria_label`, optional `id`/`aria_label`, default and explicit `placement`/`align`, enabled and disabled trigger) open via click, activate an enabled item, click a disabled item, attempt opening all-disabled and empty menus, and render SSR or `positioning="none"`
- **THEN** defaults, `data-state="open"|"closed"` on root `<div>`, trigger `<button>`, and menu `<ul>`, empty trigger rendering when both `label` and `trigger` slot are omitted, `aria-haspopup="menu"`, `aria-expanded`, trigger native `disabled` (no `aria-disabled`), `menuitem` `tabindex="-1"`, distinct per-instance hydration-stable menu `id`s (derived from explicit non-empty `id`), open-only `aria-controls`, initial focus (all-disabled unfocused; empty closed), refocus+close+single item action invocation, disabled `menuitem` `aria-disabled="true"` (no native `disabled`) open no-op, and zero inline anchor styles in SSR/`"none"` SHALL hold

### Requirement: MenuButton SHALL isolate keyboard Escape, contain outside clicks, and handle disabled lifecycle [REQ-UIEDIT-013]

- **Boundary**: `end-user`

Enabled trigger/`menuitem` `Enter`/`Space` SHALL call `preventDefault()`; `disabled` trigger SHALL skip it. Arrows/`Home`/`End` SHALL wrap enabled items. Open `Escape` SHALL close, refocus, and keep enclosing overlays open; closed SHALL propagate. Outside clicks SHALL close via id/containment; sibling handoff SHALL close prior menus; reactive `disabled` SHALL auto-close without refocus; unmount SHALL clean listeners.

#### Scenario: [EndUser] MenuButton isolates Escape when open, propagates when closed, and contains nested clicks

- **WHEN** a `MenuButton` inside an enclosing overlay receives `Escape` while closed on the trigger versus while open (on trigger, focused item, or unfocused all-disabled menu), receives `Enter`/`Space` on an enabled versus natively disabled trigger and enabled `menuitem`, navigates wrapping `ArrowDown`/`ArrowUp`/`Home`/`End`, receives clicks on a nested `<span>` inside its open `trigger` slot, inside a disabled `menuitem`/menu padding, versus outside, hands off to a sibling `MenuButton`, toggles `disabled: Signal[bool]` `False -> True` while open, and unmounts
- **THEN** `Enter`/`Space` on an enabled trigger or `menuitem` SHALL call `preventDefault()` and toggle/activate once while a natively disabled trigger returns early without `preventDefault()`, arrows/`Home`/`End` SHALL wrap enabled items, `Escape` while open SHALL close, refocus trigger, and stop propagation so enclosing overlays stay open, `Escape` on a closed trigger SHALL propagate normally, nested `<span>` clicks inside an open `trigger` slot SHALL toggle `open -> closed` once (no close-then-reopen race), clicks inside a disabled `menuitem`/menu padding SHALL keep the menu open, outside clicks and sibling handoffs SHALL close it, `disabled` `False -> True` SHALL auto-close without stealing focus, and unmount SHALL remove all listeners

### Requirement: DataEditor and selection components SHALL enforce cls hooks and three-namespace parity [REQ-UIEDIT-008]

- **Boundary**: `api`

All 7 components (`TypedDict` `*Props`; `class_name`/`class_*` raise `TypeError`) SHALL accept `cls` plus `cls_table`/`cls_row`/`cls_cell`/`cls_actions` (`DataEditor`), `cls_pill` (`Pills`), `cls_input` (`TimeInput`/`DateTimeInput`), `cls_option` (`Feedback`), and `cls_trigger`/`cls_menu`/`cls_item` (`MenuButton`), export `headless-*`/`webcompy-*` tags (incl. `date-time-input`), match 3-ns parity, and share `EditorColumnConfig`, `PillOption`, `MenuItem`.

#### Scenario: [API] All 7 data-editor and selection components satisfy cls and three-namespace parity

- **WHEN** all 7 components render with every `cls`/`cls_*` hook (`DataEditor`: `cls_table`/`cls_row`/`cls_cell`/`cls_actions`; `Pills`: `cls_pill`; `TimeInput`/`DateTimeInput`: `cls_input`; `Feedback`: `cls_option`; `LinkButton`: `cls`; `MenuButton`: `cls_trigger`/`cls_menu`/`cls_item`), receive legacy `class_name`/`class_*`, and components, `*Props`, `EditorColumnConfig`, `PillOption` (`total=True`, required `value`/`label`, `NotRequired[bool]` `disabled`), and `MenuItem` (`total=True`, `label`, `on_select: Callable[[], Any]`, `NotRequired[bool]` `disabled`) import from all 3 namespaces
- **THEN** every `cls`/`cls_*` hook SHALL append after defaults, legacy props SHALL raise `TypeError`, `headless-*` (`webcompy.ui.headless`) and `webcompy-*` (`webcompy.ui.components`/`webcompy.ui`) custom-element tags (including `headless-date-time-input`/`webcompy-date-time-input`) SHALL match, `ui.<Name> is ui.components.<Name> is not ui.headless.<Name>` and `ui.<Name>Props is ui.components.<Name>Props` SHALL hold, and `EditorColumnConfig`/`PillOption`/`MenuItem` SHALL share identity across all 3 namespaces

### Requirement: DataEditor and selection controls SHALL reject invalid arguments and dual bindings [REQ-UIEDIT-009]

- **Boundary**: `api`

Bad `DataEditor` data/`columns`/`row_key`/select entry, `Pills` `"multi"` `value`/entry, `MenuButton` `items`/entry, and non-`str` temporal values SHALL raise `TypeError`. Bad options/enums/fields/ISO `str` SHALL raise `ValueError`. Live bad inputs SHALL clear state before `REQ-REACT-019` (deferred while `QueryResult` errored/loading). Dual binds, bare `on_change`, and read-only `SignalBase` (except `DataEditor`) SHALL raise `WebComPyException`.

#### Scenario: [API] DataEditor rejects invalid data, columns, row_key, and select options

- **WHEN** `DataEditor` receives `"abc"`, `b"x"`, `bytearray(b"x")`, `memoryview(b"x")`, `{"a": 1}`, `[1, 2, 3]`, `Signal("abc")`, invalid non-`None` `field.value`, `QueryResult.data` (with `error=None`/`is_loading=False`, non-`None` `error`, or `is_loading=True`, plus live invalid updates while staged diffs or invalid cells exist, `error` clearing `non-None -> None`, and `is_loading` flipping `True -> False` with `error=None`), bad `columns` (`123`, `"abc"`, `[123]`), non-`None`/non-`str`/non-callable `row_key=123`, `num_rows="x"`, `editor_type="x"`, or missing/empty/non-`Sequence`/bare `str`/`bytes`/`bytearray`/`memoryview`/non-`Mapping`/non-`str` entry (`[123]`) select `options`
- **THEN** bad data/`columns`/`row_key`/non-`Mapping`/non-`str` select entry SHALL raise `TypeError` and bad `num_rows`/`editor_type`/missing/empty/non-`Sequence`/bare `str`/binary select `options` SHALL raise `ValueError` (`QueryResult` deferring `data` validation whenever `error` is non-`None` or `is_loading` is `True`; live invalid `DataEditor` payloads clearing staged diffs, invalid cells, bound `Field` errors, and inferred `columns` when `columns=None`, and resetting rows and baseline snapshot to `[]` with root `data-state="empty"`, emitting one empty `on_diff` without `on_change` if non-empty-to-empty, before reporting via `REQ-REACT-019`)

#### Scenario: [API] TimeInput and DateTimeInput reject non-str and invalid programmatic ISO values

- **WHEN** `TimeInput`/`DateTimeInput` receives `datetime.time(9, 30)` / `datetime.datetime(2026, 1, 1)` or programmatic invalid ISO `str` (`""`, `"25:00"`, `"12:30Z"`, `"2026-02-30T10:00"`) initially or via live `Signal`/`field.value` while draft `"99:99"` is active, versus valid ISO strings outside `min`/`max`
- **THEN** non-`str` values SHALL raise `TypeError` and invalid ISO `str` values SHALL raise `ValueError` (live invalid updates clearing draft `"99:99"`, clearing any bound `Field` parse error, and displaying `""` before reporting via `REQ-REACT-019`), while valid out-of-bounds ISO strings SHALL be allowed programmatically

#### Scenario: [API] Pills, Feedback, and MenuButton reject invalid options, values, and enums

- **WHEN** `Pills` receives `options=[]`/`123`/bare `str`/`bytes`/`bytearray`/`memoryview`, malformed entries (`[123]`, `[{"value": 1}]`, `[{"label": "A"}]`, `[{"value": 1, "label": 2}]`), `selection_mode="x"`, or `"multi"` `value="abc"` / `Signal("abc")` / `123` (initial or live `Signal`), `Feedback` receives `variant="x"`, and `MenuButton` receives `placement="x"`/`align="x"`/`positioning="x"` or malformed `items` (`"abc"`, `123`, `[123]`, `[{"on_select": fn}]`, `[{"label": 1, "on_select": fn}]`, `[{"label": "X"}]`, `[{"label": "X", "on_select": "no"}]`)
- **THEN** invalid option/enum/entry-field shapes SHALL raise `ValueError`, non-`Mapping` entries and invalid `Pills` `"multi"` `value` / `MenuButton` `items` containers SHALL raise `TypeError`, and live invalid `Pills` `"multi"` updates SHALL write `[]` to an internal validated selection signal without mutating caller's producer `Signal` before reporting via `REQ-REACT-019`

#### Scenario: [API] Controls reject dual bindings, bare on_change, and read-only SignalBase

- **WHEN** non-writable `SignalBase` (`Computed`/`ReadonlySignal`/`ReactiveList`) is passed to `DataEditor` versus `Pills`/`TimeInput`/`DateTimeInput`/`Feedback`, and all 5 controls receive `field` plus `value` (including `value=None`) or `on_change` without a bound `field`/`value` target
- **THEN** non-writable `SignalBase` SHALL stage read-only on `DataEditor` and raise `WebComPyException` on the other 4 controls, and dual bindings or bare `on_change` SHALL raise `WebComPyException` on all 5 controls

### Requirement: LinkButton SHALL enforce scheme-parameterized URL allowlisting on initial and reactive href [REQ-UIEDIT-010]

- **Boundary**: `api`

URL checks SHALL reject non-`str`, C0/DEL, leading spaces, altered schemes, `""`, `//`, `/\`, leading `\` (raw/stripped), empty-scheme `netloc`, missing/whitespace/mismatched `http(s)` `netloc`, `blob:`, and other schemes (`http(s):`, `mailto:`, relative OK). Initial bad `href` SHALL raise `ValueError`; reactive bad `href` SHALL omit `href` (with `role="link"`) and report via `REQ-REACT-019`.

#### Scenario: [API] LinkButton rejects non-str, raw C0/DEL, and unsafe URLs synchronously and reactively

- **WHEN** `LinkButton` renders valid `"mailto:a@b.com?subject=hi there"` and `"https://example.com/my page"`, omits `href` or passes `href=None`, initializes with `""`, `" https://example.com"`, `"//evil.example"`, `r" /\evil.example/x"`, `r"/ \evil.example/x"`, `r" \evil.example/x"`, `r"\evil.example"`, `r"\\evil.example"`, `r"/\evil.example"`, `r"\/evil.example"`, `"ht tp://example.com"`, `"java script:1"`, `"http:foo"`, `"http://"`, `"http: //evil.com"`, `"https: //evil.com"`, `"http:/ /evil.com"`, `"https:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`, `"java\tscript:1"`, `"/a\x00b"`, `"https://example.com/a\nb"`, `"\x7fjavascript:1"`, `"javascript:1"`, `"blob:x"`, non-`str` `123`, or unsafe `Signal` (including `disabled=True`), and later updates a valid `Signal` to `"javascript:1"` or `None` (enabled and disabled)
- **THEN** valid spaces SHALL remain intact, omitted/`None`, non-`str`, leading ASCII space `" https://example.com"`, raw/space-stripped prefix bypasses, authority-less or space-split/whitespace-authority `http:`/`https:` (`"http:foo"`, `"http://"`, `"http: //evil.com"`, `"http:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`), raw C0/DEL, `"ht tp://example.com"`, `"javascript:1"`, and initial invalid URLs SHALL raise `ValueError`, and reactive unsafe or non-`str` updates SHALL omit `href` in DOM (keeping `role="link"`) and report `ValueError` via the reactive error pipeline

### Requirement: DataEditor SHALL normalize duck-typed scientific tabular inputs and preserve empty schemas [REQ-UIEDIT-018]

- **Boundary**: `api`

`DataEditor` SHALL accept duck-typed scientific tabular inputs without importing optional libraries (emitting `list[dict[str, Any]]` from `on_change`), preserve zero-row column schemas across headers, dynamic row addition, and static resets, honor optional `max_rows` (`None` unlimited), evaluate non-sequence empty states without calling `len()`, and clear state before reporting live `TypeError` or `ValueError`.

#### Scenario: [API] DataEditor edits scientific inputs, empty schemas, max_rows, and fails closed on live ValueError

- **WHEN** `DataEditor` receives pandas/polars `DataFrame` mocks (including 0-row frames with `num_rows="dynamic"` and static `reset_token`), PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, empty and non-empty columnar mappings (`{"a": []}`, mismatched lengths), 1D/2D/0D/3D `ndarray`s, optional `max_rows`, `QueryResult` wrapping `{"a": []}` or `ArrowTableBytes`, and live `Signal`/`QueryResult` updates with mismatched columns or 3D `ndarray`s
- **THEN** supported inputs SHALL normalize with `on_change` returning `list[dict[str, Any]]`, 0-row schemas SHALL preserve headers across empty render, dynamic row addition, and static reset, `{"a": []}` SHALL report `data-state="empty"`, `max_rows` SHALL cap rows or reject invalid values, and live `TypeError`/`ValueError` updates SHALL clear diffs, errors, inferred columns, and rows to `data-state="empty"` before raising
