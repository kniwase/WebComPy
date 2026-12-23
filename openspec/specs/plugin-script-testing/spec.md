# plugin-script-testing Specification

## Purpose

Verification specification for `plugin-script`: each requirement traces exactly one `REQ-PLGSCR-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed descriptors and generated HTML strings, without a browser or network access.

## Requirements

### Requirement: descriptor fields verification [TEST-PLGSCR-001]
- **Traces**: `REQ-PLGSCR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; attribute-only default fields, explicit inline script/condition/in_head/pre_paint retention
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `PluginScript(attrs={"type": "text/javascript"})` stores `attrs` verbatim with `script` `None`, `condition` `None`, `in_head` `False`, and `pre_paint` `False`; explicit `script`, `condition`, `in_head`, and `pre_paint` values are retained verbatim.

#### Scenario: Traced requirement 001 holds
- **WHEN** descriptors are constructed with attribute-only, inline, conditional, head, and pre-paint argument sets
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: static rendering verification [TEST-PLGSCR-002]
- **Traces**: `REQ-PLGSCR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unconditional head external script, unconditional body inline script, zero wrapper emission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated HTML contains `<script type="text/javascript" src="https://example.com/lib.js"></script>` inside `<head>` for `in_head=True` and `<script type="text/javascript">console.log('hello')</script>` at the end of `<body>` for an inline descriptor, with no wrapper marker `(function(){` for either case.

#### Scenario: Traced requirement 002 holds
- **WHEN** HTML is generated from an unconditional head descriptor and an unconditional inline descriptor
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: conditional wrapper verification [TEST-PLGSCR-003]
- **Traces**: `REQ-PLGSCR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; verbatim condition wrapper, src+script onload vs inline-only gate, head/pre-paint vs body target, multi-script independent wrappers
- **Pass-Criteria**: The traced behavior SHALL hold exactly: HTML contains the condition verbatim in a `(function(){` wrapper; `src` with `script` sets `onload`; inline-only has no `createElement` or `onload`; head and pre-paint wrappers use `document.head.appendChild`, the body case uses `document.body.appendChild`; two descriptors yield two wrappers.

#### Scenario: Traced requirement 003 holds
- **WHEN** HTML is generated from conditional external, conditional inline-only, head, pre-paint, body, and paired descriptors
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: public import verification [TEST-PLGSCR-004]
- **Traces**: `REQ-PLGSCR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; PluginScript import from webcompy.app, exact five-field dataclass signature
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `from webcompy.app import PluginScript` succeeds and the imported class field names equal `{attrs, script, condition, in_head, pre_paint}`.

#### Scenario: Traced requirement 004 holds
- **WHEN** `PluginScript` is imported from `webcompy.app` and its dataclass fields are inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: pre-paint ordering verification [TEST-PLGSCR-005]
- **Traces**: `REQ-PLGSCR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; pre_paint=True head placement after dynamic styles and before stylesheet links with in_head unset
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in generated HTML, the dynamic style marker index is less than the pre-paint script index, which is less than the stylesheet link index, with `in_head` unset on the pre-paint descriptor.

#### Scenario: Traced requirement 005 holds
- **WHEN** HTML is generated from a page with a dynamic style, a `pre_paint=True` descriptor with `in_head` unset, and a linked stylesheet
- **THEN** every stated pass criterion SHALL hold with exact string-index ordering
