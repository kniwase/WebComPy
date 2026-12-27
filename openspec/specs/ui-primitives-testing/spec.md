# ui-primitives-testing Specification

## Purpose

Verification specification for `ui-primitives`: each requirement traces exactly one `REQ-UIPRIM-*` requirement to deterministic tier-1 pass criteria, exercisable in-process with in-process component renders, import identity assertions, and stylesheet-content assertions, without a real browser or network access.

## Requirements

### Requirement: Headless behavior contract verification [TEST-UIPRIM-001]

- **Traces**: `REQ-UIPRIM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user; open/closed `data-state`, keyboard dismiss/arrow focus, no visual styles beyond structural CSS
- **Pass-Criteria**: The traced behavior SHALL hold exactly: roots carry the exact `data-state` per state; style text has no color, spacing, typography, border, shadow, or decorative-animation declarations beyond structural rules; dispatched Escape/arrow events dismiss or move focus with no user handler.

#### Scenario: Traced requirement 001 holds

- **WHEN** headless components are rendered in each state and keyboard events are dispatched through the in-process renderer
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Headless class pass-through verification [TEST-UIPRIM-002]

- **Traces**: `REQ-UIPRIM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; root `cls` and part `cls_*`, static/`CssClass`/reactive `ClassValue`, user-last ordering, `RenderContext` collection, `class_name`/`class_*` `TypeError`
- **Pass-Criteria**: SHALL hold: root and part class lists place framework classes first and user `cls`/`cls_*` last (reactive + `CssClass` registered); `class_name`/`class_*` raise `TypeError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** single-part and multi-part headless components render with static, `CssClass`, and reactive `cls`/`cls_*` props and with legacy `class_name`/`class_*`
- **THEN** every stated pass criterion SHALL hold with exact value equality and `TypeError` rejection

### Requirement: Themed composition verification [TEST-UIPRIM-003]

- **Traces**: `REQ-UIPRIM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; themed vs headless parity, token defaults, static/`CssClass`/reactive `cls` and `cls_*` ordered last, `class_name`/`class_*` `TypeError`
- **Pass-Criteria**: SHALL hold: themed role, `data-state`, and keyboard outcome equal headless; `cls`/`cls_*` follow themed defaults; `class_name`/`class_*` raise `TypeError`.

#### Scenario: Traced requirement 003 holds

- **WHEN** themed counterparts render and interact in-process with and without rich `cls`/`cls_*` props and with legacy `class_name`/`class_*`
- **THEN** every stated pass criterion SHALL hold with exact value equality and `TypeError` rejection

### Requirement: Two-layer import path verification [TEST-UIPRIM-004]

- **Traces**: `REQ-UIPRIM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: api; `Spinner` from headless, components, and top-level namespaces, identity of themed imports
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the `webcompy.ui.headless` import is not the `webcompy.ui.components` import, and the `webcompy.ui` import is the `webcompy.ui.components` import.

#### Scenario: Traced requirement 004 holds

- **WHEN** `Spinner` is imported from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Primitive stylesheet delivery verification [TEST-UIPRIM-005]

- **Traces**: `REQ-UIPRIM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user; primitives stylesheet imported by the aggregated UI stylesheet, components-layer placement, stylesheet link in served and generated document heads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the aggregated stylesheet imports the primitives stylesheet inside the existing layer ordering; the primitive rules appear inside the components layer; generated head HTML links `/_webcompy-ui/index.css`.

#### Scenario: Traced requirement 005 holds

- **WHEN** the aggregated stylesheet text is read and head HTML is generated in-process for a themed-primitives application
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Spinner pair verification [TEST-UIPRIM-006]

- **Traces**: `REQ-UIPRIM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: end-user; `label`, `aria-label` fallback, neither supplied, `data-state="loading"`, reduced-motion CSS
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `label` yields `role="status"`, `data-state="loading"`, and exact label text with no `aria-label`; `aria_label` alone yields that exact `aria-label`; reduced-motion CSS sets spinner `animation` to `none`.

#### Scenario: Traced requirement 006 holds

- **WHEN** headless and themed `Spinner` are rendered with label, `aria_label`, and neither prop, and the primitives stylesheet text is read
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: File control pairs verification [TEST-UIPRIM-007]

- **Traces**: `REQ-UIPRIM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 3-namespace identity, element names, `cls`/`cls_*` order, `class_name`/`class_*` `TypeError`, `@layer components` tokens, AA contrast, reduced motion
- **Pass-Criteria**: SHALL hold: headless != themed, top-level == themed; element names match; `cls`/`cls_*` follow defaults; `class_name`/`class_*` raise `TypeError`; CSS meets AA and reduced motion.

#### Scenario: Traced requirement 007 holds

- **WHEN** both file controls and props types are imported from all three namespaces, rendered with `cls`/`cls_*` and legacy `class_name`, and stylesheet token pairs are evaluated
- **THEN** every stated pass criterion SHALL hold with exact value equality
