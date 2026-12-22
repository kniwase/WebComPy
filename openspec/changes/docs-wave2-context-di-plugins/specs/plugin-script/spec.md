# Spec Delta

## ADDED Requirements

### Requirement: PluginScript shall be a typed descriptor for script loading [REQ-PLGSCR-001]

- **Boundary**: `api`

The framework SHALL provide a `PluginScript` dataclass with `attrs` (required attribute mapping), `script` (optional inline body, default `None`), `condition` (optional runtime expression, default `None`), `in_head` (default `False`), and `pre_paint` (default `False`).

#### Scenario: [API] Creating a PluginScript with only attributes

- **WHEN** a developer creates `PluginScript(attrs={"type": "text/javascript", "src": "https://example.com/lib.js"})`
- **THEN** `attrs` SHALL store the provided mapping
- **AND** `script` SHALL default to `None`, `condition` SHALL default to `None`, `in_head` SHALL default to `False`, and `pre_paint` SHALL default to `False`

#### Scenario: [API] Creating a PluginScript with inline code

- **WHEN** a developer creates `PluginScript(attrs={"type": "text/javascript"}, script="console.log('hello')")`
- **THEN** `script` SHALL store `"console.log('hello')"`
- **AND** no `src` attribute SHALL be required in `attrs`

#### Scenario: [API] Creating a PluginScript with a condition

- **WHEN** a developer creates `PluginScript(attrs={"src": "https://example.com/lib.js"}, condition="location.search.includes('debug')")`
- **THEN** `condition` SHALL store the expression and the script SHALL load only when that expression evaluates truthy

#### Scenario: [API] Creating a PluginScript for head placement

- **WHEN** a developer creates `PluginScript(attrs={"src": "https://example.com/lib.js"}, in_head=True)`
- **THEN** `in_head` SHALL store `True` and the script SHALL render in `<head>`

#### Scenario: [API] Creating a PluginScript for pre-paint placement

- **WHEN** a developer creates `PluginScript(attrs={}, script="initEarly()", pre_paint=True)`
- **THEN** `pre_paint` SHALL store `True`
- **AND** the script SHALL use the pre-paint `<head>` slot even when `in_head` is `False`

### Requirement: PluginScript with no condition shall render as a static script tag [REQ-PLGSCR-002]

- **Boundary**: `contract`

When `condition` is `None`, HTML generation SHALL emit the descriptor as a static `<script>` element carrying `attrs` and the inline `script` body, placed in the pre-paint `<head>` slot when `pre_paint` is `True`, else in `<head>` when `in_head` is `True`, else at the end of `<body>`; no wrapper `<script>` SHALL be generated.

#### Scenario: [Contract] Static script rendering

- **WHEN** HTML generation processes `PluginScript(attrs={"type": "text/javascript", "src": "https://example.com/lib.js"}, in_head=True)`
- **THEN** the output SHALL contain `<script type="text/javascript" src="https://example.com/lib.js"></script>` in `<head>`
- **AND** no wrapper `<script>` SHALL be generated for the descriptor

#### Scenario: [Contract] Static inline script rendering

- **WHEN** HTML generation processes `PluginScript(attrs={"type": "text/javascript"}, script="console.log('hello')")`
- **THEN** the output SHALL contain `<script type="text/javascript">console.log('hello')</script>` at the end of `<body>`

### Requirement: PluginScript with a condition shall render as a self-contained wrapper script [REQ-PLGSCR-003]

- **Boundary**: `contract`

When `condition` is set, HTML generation SHALL emit a wrapper `<script>` placed by `pre_paint`, then `in_head`, else end of `<body>`. With `src` in `attrs`, it creates a `<script>` element, copies `attrs`, sets `script` as `onload` if set, and appends to `document.head` if `pre_paint` or `in_head`, else `document.body`; without `src`, it runs `script` inline in the gate.

#### Scenario: [Contract] Conditional script rendering

- **WHEN** HTML generation processes `PluginScript(attrs={"type": "text/javascript", "src": "https://example.com/eruda.min.js"}, condition="new URLSearchParams(location.search).get('debug') === 'True'")`
- **THEN** the output SHALL contain a wrapper `<script>` whose JavaScript checks `new URLSearchParams(location.search).get('debug') === 'True'` verbatim
- **AND** the created `<script>` element SHALL be appended only when the condition evaluates truthy

#### Scenario: [Contract] Conditional script with inline code on load

- **WHEN** HTML generation processes `PluginScript(attrs={"src": "https://example.com/debug.js"}, condition="location.hash === '#debug'", script="initDebug()")`
- **THEN** the wrapper JavaScript SHALL create the `<script>` element and set `onload` to execute `initDebug()`
- **AND** `initDebug()` SHALL run only after the external script loads

#### Scenario: [Contract] Conditional inline-only script (no src)

- **WHEN** HTML generation processes `PluginScript(attrs={}, condition="location.search.includes('debug')", script="console.log('hello')")`
- **THEN** the wrapper JavaScript SHALL execute `console.log('hello')` directly inside the condition block
- **AND** no `onload` assignment or created `<script>` element SHALL be generated

#### Scenario: [Contract] Conditional head script

- **WHEN** HTML generation processes `PluginScript(attrs={"src": "https://example.com/lib.js"}, condition="true", in_head=True)`
- **THEN** the wrapper `<script>` SHALL be placed in `<head>`
- **AND** the wrapper JavaScript SHALL append the created element to `document.head`

#### Scenario: [Contract] Conditional pre-paint inline script

- **WHEN** HTML generation processes `PluginScript(attrs={}, condition="document.cookie.includes('x=1')", script="applyX()", pre_paint=True)`
- **THEN** the wrapper `<script>` SHALL be emitted in the `<head>` pre-paint slot before stylesheet `<link>` tags

#### Scenario: [Contract] Multiple conditional scripts

- **WHEN** app configuration `scripts` contains two `PluginScript` instances, both with conditions
- **THEN** the output SHALL contain two separate wrapper `<script>` tags
- **AND** each wrapper SHALL evaluate its own condition independently

### Requirement: PluginScript shall be accessible from the public API [REQ-PLGSCR-004]

- **Boundary**: `api`

The `PluginScript` dataclass SHALL be importable from `webcompy.app` as `from webcompy.app import PluginScript`, so framework users can construct descriptors without a private import path.

#### Scenario: [API] Importing PluginScript

- **WHEN** a developer writes `from webcompy.app import PluginScript`
- **THEN** the import SHALL succeed and `PluginScript` SHALL denote the `PluginScript` dataclass

### Requirement: PluginScript with pre_paint=True shall render in the pre-paint head slot before stylesheets [REQ-PLGSCR-005]

- **Boundary**: `contract`

When `pre_paint` is `True`, HTML generation SHALL emit the script in the `<head>` pre-paint slot: after dynamic `<style>` elements and before external `<link rel="stylesheet">` tags, regardless of `in_head`.

#### Scenario: [Contract] Pre-paint script precedes stylesheet links

- **WHEN** HTML generation renders a page with `PluginScript(attrs={}, script="document.documentElement.dataset.ready='1'", pre_paint=True)` and linked stylesheets
- **THEN** the inline `<script>` SHALL appear inside `<head>` after dynamic `<style>` elements and before `<link rel="stylesheet">` tags

## REMOVED Requirements

### Requirement: PluginScript shall be a typed descriptor for script loading
**Reason**: Refreshed with a REQ-PLGSCR identifier and a single Boundary, with verified field defaults.
**Migration**: Replaced by REQ-PLGSCR-001 in the ADDED Requirements of this delta.

### Requirement: PluginScript with no condition shall render as a static script tag
**Reason**: Refreshed with a REQ-PLGSCR identifier and a single Boundary; placement now follows `pre_paint`, then `in_head`.
**Migration**: Replaced by REQ-PLGSCR-002 in the ADDED Requirements of this delta.

### Requirement: PluginScript with a condition shall render as a self-contained wrapper script
**Reason**: Refreshed with a REQ-PLGSCR identifier and a single Boundary; the over-length body is split between the Requirement prose and its Scenarios.
**Migration**: Replaced by REQ-PLGSCR-003 in the ADDED Requirements of this delta.

### Requirement: PluginScript shall be accessible from the public API
**Reason**: Refreshed with a REQ-PLGSCR identifier and a single Boundary, without the source file path.
**Migration**: Replaced by REQ-PLGSCR-004 in the ADDED Requirements of this delta.

### Requirement: PluginScript with pre_paint=True shall render in the pre-paint head slot before stylesheets
**Reason**: Refreshed with a REQ-PLGSCR identifier and a single Boundary; ordering is stated without an immediacy claim.
**Migration**: Replaced by REQ-PLGSCR-005 in the ADDED Requirements of this delta.
