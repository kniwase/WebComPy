# ui-charts-and-media-testing Specification

## Purpose

Verification specification for `ui-charts-and-media`: maps `REQ-UICHART-001` through `REQ-UICHART-008` 1-to-1 to deterministic tier-1 tests plus `TEST-UICHART-FLOW-001` (`tier-2`) for real-browser SVG XML namespace rendering, geometry, and same-class tooltip ID uniqueness.

## Requirements

### Requirement: Chart data normalization and QueryResult verification [TEST-UICHART-001]

- **Traces**: `REQ-UICHART-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; union rows, `x`/`y` (dedup/bad type), `QueryResult[R]`, `SignalBase`/`QR.data` `None`/bad
- **Pass-Criteria**: SHALL hold: `error`>`is_loading`>empty>`ready` (deferring check while errored/loading); `data-fetching`/`data-stale` ready-only; union-key infer; `x=None`/`Scatter`; `y` dedup; bad `TypeError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** charts render `QueryResult[R]` precedence states (`is_fetching`/`is_stale`, `error`+invalid initial/live `data`, `is_loading=True`+invalid initial/live `data`, `error` clearing `non-None -> None` or `is_loading` flipping `True -> False` with invalid `data`, invalid initial/live `data` with `error=None` and `is_loading=False`), direct `None`, duplicate `y=["a", "a"]`, invalid `x=1`/`y=123`/`y=[1]`/`y=b"a"`, partial missing `y=["present", "missing"]` vs all-missing explicit `x`/`y` or `y=[]`, `SignalBase` rows (sparse union-of-keys `Mapping`, `@dataclass`, `.to_dict()`, with mixed-type `bool`/`None`/non-num/all-`None` `y`, updated to `None` and `"bad"`), `LineChart`/`BarChart`/`AreaChart` `x=None, y=None`, `ScatterChart` (`x=None, y=None` 1 vs 2 vs 3 num, `x=None` + explicit `y`, explicit `x` + `y=None`), `123`, `"abc"`, `b"xy"`, `bytearray`, `memoryview`, `{"a": 1}`, and `[1, 2, 3]`
- **THEN** every state, initial or live non-`None` `error` or `is_loading=True` deferring `QueryResult.data` check (no sync/live raise), `data-fetching`/`data-stale` on ready roots (omitted when inactive and on all non-ready roots `"loading"`/`"error"`/`"empty"`), `refetch()` (failing `refetch()` contained and reported via the error-handling pipeline), axis fallback (union-of-keys numeric inference where >=1 finite non-`bool` qualifies; `Line`/`Bar`/`Area` `x=None, y=None` numeric `y` and `ScatterChart` `>=2`-col `x` first/`y` remaining), non-finite cell handling, duplicate `y` order-preserving dedup, partial-missing skip, empty all-missing/`y=[]`/`Signal(None)` cols, sync `TypeError` for bad `x`/`y` types or `error=None` and `is_loading=False` bad data, and live/error-clear/loading-finish `TypeError` via `REQ-REACT-019` (empty rows written first) SHALL match pass criteria

### Requirement: Chart responsive SVG geometry and token cycling verification [TEST-UICHART-002]

- **Traces**: `REQ-UICHART-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `aria_label`>`title`>type, visible HTML `title`, `legend`, headless/themed, `i % 8`, 0-anchor & degenerate bounds, grouped `Bar`, non-finite
- **Pass-Criteria**: SHALL hold: `data-state`; `aria-label`/visible HTML `title` (no SVG `<title>`)/`legend`; zero color; `i % 8`; `--color-chart-1..8`; 0-anchor & bounds; grouped `Bar`; neg `height>=0`; split/omit.

#### Scenario: Traced requirement 002 holds

- **WHEN** all 4 headless and themed charts render 9-series (`legend=None`/`False`; grouped multi-series `BarChart`), 1-series (`legend=None`/`True`), `title="Monthly Sales"` (ready vs non-ready) and `aria_label=""`/`title="   "` fallback, explicit numeric vs categorical `x` (incl. duplicate `BarChart` categories, `None`/non-finite `x`, and `ScatterChart` mixed/categorical explicit `x`), non-constant `[5, 10]`/`[-10, -5]`, constant `[5, 5]`, `[-5, -5]`, `[0, 0]`, single-point, neg `BarChart`, `NaN`/`Inf`/`-Inf`/`10**400` (incl. `ScatterChart` `x`), and all-non-finite (incl. `ScatterChart` all-non-finite explicit `x`)
- **THEN** non-ready states (`"loading"`, `"error"`, `"empty"`, incl. all-non-finite explicit-`x` `ScatterChart`) omit `<svg>`, `data-state`, visible HTML `title` in `"ready"` (omitted when `None`/blank or non-ready, no SVG `<title>`), `aria-label` precedence (blank treated as absent)/`legend` defaults and overrides, `BarChart` categorical (row-order slots for duplicate categories, `bool` categorical, skipping `None`/non-finite `x`) vs `LineChart`/`AreaChart` linear-numeric-or-categorical `x` (skipping/splitting `None`/non-finite `x`) vs `ScatterChart` numeric-only explicit `x` (omitting non-numeric/`bool`/`None`/non-finite `x` points, `"empty"` without `<svg>` if all omitted), headless zero-style `i % 8` index (`"0"`..`"7"`), themed token CSS, non-constant `BarChart`/`AreaChart` 0-anchoring (`[0, 10]`, `[-10, 0]`), exact degenerate bounds (`[v - 1, v + 1]`/`[0, 1]` on `LineChart`/`ScatterChart` and `LineChart`/`AreaChart` numeric `x`-domains vs `0`-anchored `[0, v + 1]`/`[v - 1, 0]`/`[0, 1]` on `BarChart`/`AreaChart` `y`-domains), grouped side-by-side bars, finite geometry, and split/omit/empty handling (incl. `10**400` `OverflowError` treated as non-finite without crashing) SHALL hold

### Requirement: Interactive SVG charts real-browser XML namespace rendering verification [TEST-UICHART-FLOW-001]

- **Traces**: `REQ-UICHART-002`, `REQ-UICHART-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; real Pyodide CSR mount, reactive `QueryResult[R]`, `<svg>`/`<path>`/`<circle>`/`<rect>`, same-class tooltip IDs
- **Pass-Criteria**: SHALL hold in real browser: `namespaceURI == "http://www.w3.org/2000/svg"`, non-zero geometry, and unique active tooltip IDs across 2 same-class charts.

#### Scenario: Traced real-browser SVG namespace rendering holds

- **WHEN** Pyodide mounts all 4 charts (plus two `LineChart` instances inside an enclosing bubble-phase overlay) transitions `QueryResult[R]` from loading to ready data, focuses markers, and triggers hover-only `mouseenter` followed by `Escape` (on `document.body`)
- **THEN** `namespaceURI` SHALL equal `"http://www.w3.org/2000/svg"`, rendered SVG geometry bounding boxes SHALL be non-zero, active tooltip IDs SHALL be unique across the two same-class instances, and hover-only `Escape` SHALL dismiss the tooltip while keeping the enclosing overlay open

### Requirement: Chart hover and keyboard tooltip verification [TEST-UICHART-003]

- **Traces**: `REQ-UICHART-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `tabindex="0"`/`aria-label`, hover/focus `(series, x, y)`, open/closed `Escape`, leave `"ready"`/data change, SSR omit
- **Pass-Criteria**: SHALL hold: hover/focus shows `(series, x, y)` tooltip; open `Escape` isolates; leave `"ready"`/data change clears & detaches; closed propagates; SSR omits (unique IDs in unit/`tier-2`).

#### Scenario: Traced requirement 003 holds

- **WHEN** focusable markers receive hover-only `mouseenter` + `Escape`, `mouseenter`/`mouseleave`, focus + `Escape`, closed-tooltip `Escape`, blur, ready-with-open-tooltip transitions to `"loading"`/`"error"`/`"empty"` or updates the dataset, unmount, and SSR rendering (recording port + spy event verifying `capture=True`, cleanup, and open-only propagation stop; real overlay non-closure and same-class ID uniqueness verified in `TEST-UICHART-FLOW-001` and unit tests)
- **THEN** `tabindex="0"`, `aria-label`, tooltip linkage with `(series, x, y)` text content, open-only dismissal and propagation stop, immediate tooltip dismissal and capture-phase `document` `keydown` listener removal on leaving `"ready"` or dataset change (letting subsequent `Escape` propagate), closed-tooltip propagation, listener removal on close/unmount, and tooltip/`aria-describedby` omission on dismiss/SSR SHALL hold

### Requirement: AudioPlayer playback and Blob URL lifecycle verification [TEST-UICHART-004]

- **Traces**: `REQ-UICHART-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; URLs, `None`/buf, `controls`/`autoplay`/`loop`/`muted`, no `data-state`, `aria_label`, MIME/ext, `#t=`, `downloadable`, dedup, revoke, `disabled`
- **Pass-Criteria**: SHALL hold: `controls` on/`autoplay`/`loop`/`muted` off; no `data-state`; `#t=<s>`; `None` omits `src`; MIME+ext; `"Download audio"`; dedup; revoke.

#### Scenario: Traced requirement 004 holds

- **WHEN** `AudioPlayer` runs allowlisted URLs (`#old`), `controls` (`False` vs default `True`), `autoplay`/`loop`/`muted` (default off vs enabled), accessible label, `start_time=60`/`12.5`/`0`, binary audio toggling `None`/bytes/zero-byte `b""` (CSR+SSR), default non-downloadable mode, downloadable mode (omitted/`"clip"`/`"clip."`/leading-dot `".mp3"`/`".hidden"`/`"clip.mp3."`/`"dir/.mp3"` with `"audio/mpeg"`/`"audio/wav"`/`"AUDIO/OGG; codecs=opus"`, whitespace `"   "`/parameter-only `"; codecs=opus"`, unknown `"audio/x-custom"` (incl. `"clip."`), plus `"clip.ogg"`, vs URL vs binary updating `b"v1"` -> `b"v2"` before download), and unmount
- **THEN** omitted `data-state`, default `controls` (`False` omits) and omitted `autoplay`/`loop`/`muted` unless enabled, label forwarding, `#t=60`/`#t=12.5` (`#old` at `0`), CSR+SSR `src` omission, default button omission, full playback MIME vs lowercased base `"audio/ogg"` download (`.mp3`/`.wav`/`.ogg`, `"audio.mp3"`/`"clip.wav"`/`"audio.ogg"`/`"clip.mp3"` for `"clip."`/`".mp3"`/`".hidden.mp3"`/`"clip.mp3"` for `"clip.mp3."`/`"dir/.mp3"`, deduping `"clip.ogg"`), whitespace/parameter-only MIME fallback to `"audio/mpeg"`, live `b"v2"` payload, unextended unknown-MIME filename without trailing dots (`"clip."`→`"clip"`), `"Download audio"` `<button type="button">` enabled for `b""`, object URL revocation, and reactive `disabled` SHALL hold

### Requirement: VideoPlayer playback, poster/track validation, and Blob URL verification [TEST-UICHART-005]

- **Traces**: `REQ-UICHART-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `<video>`, `controls`/`autoplay`/`loop`/`muted`, `None`/buf, no `data-state`, `aria_label`, MIME/ext, `#t=`, `poster`/`<track>`, `downloadable`, dedup, revoke
- **Pass-Criteria**: SHALL hold: `<video>`, `controls` on/`autoplay`/`loop`/`muted` off, no `data-state`/`None`, `#t=<s>`, `<track>`; MIME+ext; `"Download video"`; dedup; revoke.

#### Scenario: Traced requirement 005 holds

- **WHEN** `VideoPlayer` runs allowlisted URLs, `controls` (`False` vs default `True`), `autoplay`/`loop`/`muted` (default off vs enabled), accessible label, binary video toggling `None`/bytes/zero-byte `b""` (CSR+SSR), `start_time=3`/`0`, absent vs valid `poster`, ordered `<track>` items (absent optional fields), default non-downloadable mode, downloadable mode (omitted/`"clip"`/`"clip."`/leading-dot `".mp4"`/`"clip.mp4."`/`"dir/.mp4"` with `"VIDEO/MP4; codecs=avc1"`/`"video/webm"`, whitespace `"   "`/parameter-only `"; codecs=avc1"`, unknown `"video/x-custom"` (incl. `"clip."`), plus `"clip.mp4"`, vs URL vs binary updating `b"v1"` -> `b"v2"` before download), and unmount
- **THEN** playback attrs (default `controls`, `False` omits; `autoplay`/`loop`/`muted` omitted unless enabled), omitted `data-state`, label forwarding, omitted absent `poster`/track attrs (never `"None"`), `#t=`, CSR+SSR `src` omission, track order, default button omission, full playback MIME vs lowercased base `"video/mp4"` download (`.mp4`/`.webm`, `"video.mp4"`/`"clip.webm"`/`"clip.mp4"` for `"clip."`/`".mp4"`/`"clip.mp4"` for `"clip.mp4."`/`"dir/.mp4"`, deduping `"clip.mp4"`), whitespace/parameter-only MIME fallback to `"video/mp4"`, live `b"v2"` payload, unextended unknown-MIME filename without trailing dots (`"clip."`→`"clip"`), `"Download video"` `<button type="button">` enabled for `b""`, reactive `disabled`, and object URL revocations SHALL hold

### Requirement: Media URL allowlist, start_time, and preload validation verification [TEST-UICHART-006]

- **Traces**: `REQ-UICHART-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; space/`HTTPS:`, `preload`, non-`str`, C0/DEL, leading space, bad scheme/`netloc`, raw/stripped `\`, live `src`, `start_time`/`filename`
- **Pass-Criteria**: SHALL hold: space/`HTTPS:` kept; `1e-7`→`#t=0.0000001`; `preload=""`/`None`; bad `src` `TypeError`; bad URL/authority/empty `blob:`/non-finite or `<0` `start_time`/`preload`/`mime_type`/`filename` `ValueError`.

#### Scenario: Traced requirement 006 holds

- **WHEN** players test `"/media/my song.mp3"`, `"https://example.com/my song.mp3"`, `"HTTPS://example.com/a.mp3"`, `start_time=1e-7`, `start_time=-0.0`, `preload=""` / `preload=None`, `Signal[str]`/`123`/live `Signal` mutating `b"x"`→`"bad"`, `""`, `" https://example.com"`, `"//evil.example/x"`, `r" /\evil.example/x"`, `r"/ \evil.example/x"`, `r" \evil.example/x"`, `r"\evil.example/x"`, `r"\\evil.example/x"`, `r"/\evil.example/x"`, `r"\/evil.example/x"`, `"ht tp://example.com/a.mp3"`, `"java script:1"`, `"http:foo"`, `"http://"`, `"http: //evil.com"`, `"https: //evil.com"`, `"http:/ /evil.com"`, `"https:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`, `"blob:"`, `"blob: "`, `"blob://"`, `"blob:// "`, `"blob://\u00a0"`, `"blob:// /"`, `"blob: /"`, `"blob:///"`, `"blob:?"`, `"blob:#"`, `"blob:\u00a0"`, `"java\tscript:1"`, `"/media/clip\x00.mp3"`, `"https://example.com/a\nb"`, `"\x7fjavascript:1"`, `"vbscript:1"`, `"data:"`, `"file:"`, `start_time=True`/`"5"`/`-1`/`float("nan")`/`float("inf")`/`float("-inf")`/`10**400`, `preload="invalid"`, `mime_type=123`, and `filename="  "` / `"."` / `".."` / `"..."` / `" . . "` / `123` (incl. `downloadable=False`)
- **THEN** valid URL preservation, `start_time=1e-7`→`#t=0.0000001` (`-0.0` preserving URL), `preload=""` acceptance and `preload=None` omission, initial/live `TypeError` (live clearing rendered `src`, disabling download, skipping `create_object_url`), and exact `ValueError` rejections (incl. `" https://example.com"`, raw/space-stripped prefix bypasses, authority-less/space-split/whitespace-authority `http(s)` (`"http:foo"`, `"http://"`, `"http: //evil.com"`, `"http:/ /evil.com"`, `"https: / /evil.com"`, `"http://\u00a0evil.com"`, `"http://evil .com"`), empty/degenerate `blob:` (incl. `"blob:// "`, `"blob://\u00a0"`, `"blob:// /"`, `"blob: /"`, `"blob:///"`), and `"ht tp://example.com/a.mp3"`), `start_time` (incl. `inf`/`-inf`/`nan`), `preload`, non-`str` `mime_type`, and blank/dot-only/non-`str` `filename` (even when `downloadable=False`) SHALL hold

### Requirement: Chart and media cls hooks and three-namespace parity verification [TEST-UICHART-007]

- **Traces**: `REQ-UICHART-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `*Props` `cls`/`cls_*`, `class_name` `TypeError`, 3-ns component/`*Props` relation, `MediaTrack` (required `src`, optional metadata) identity
- **Pass-Criteria**: SHALL hold: all 6 append `cls`/`cls_*`, reject `class_name`, satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`), `ui.<Name>Props is ui.components.<Name>Props`, and share `MediaTrack`.

#### Scenario: Traced requirement 007 holds

- **WHEN** all 6 components run `cls`/`class_name` checks and components, `*Props`, and `MediaTrack` import from all 3 namespaces
- **THEN** class ordering, `TypeError`, tags, `*Props` relation, and `MediaTrack` identity SHALL hold

### Requirement: Chart scientific tabular adapter verification [TEST-UICHART-008]

- **Traces**: `REQ-UICHART-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pandas/polars/PyArrow/`ArrowTableBytes`, columnar `Mapping`, 1D single `"value"` series, 2D/0D/3D `ndarray`, `max_rows`, live `Signal`/`QueryResult` `TypeError`/`ValueError` fail-closed
- **Pass-Criteria**: SHALL hold: 1D `ndarray` plots exactly one `"value"` series; `max_rows` caps or rejects; invalid static shapes raise; live `TypeError`/`ValueError` clears to `"empty"` before reporting.

#### Scenario: Traced requirement 008 holds

- **WHEN** charts render scientific tabular inputs, 1D/2D/0D/3D `ndarray`s, `max_rows`, legacy invalid inputs, and live `TypeError`/`ValueError` updates
- **THEN** single-series 1D geometry, normalized series, caps, rejections, and live fail-closed clearing SHALL hold
