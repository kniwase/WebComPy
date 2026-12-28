## MODIFIED Requirements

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

### Requirement: File control pairs verification [TEST-UIPRIM-007]

- **Traces**: `REQ-UIPRIM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 3-namespace identity, element names, `cls`/`cls_*` order, `class_name`/`class_*` `TypeError`, `@layer components` tokens, AA contrast, reduced motion
- **Pass-Criteria**: SHALL hold: headless != themed, top-level == themed; element names match; `cls`/`cls_*` follow defaults; `class_name`/`class_*` raise `TypeError`; CSS meets AA and reduced motion.

#### Scenario: Traced requirement 007 holds

- **WHEN** both file controls and props types are imported from all three namespaces, rendered with `cls`/`cls_*` and legacy `class_name`, and stylesheet token pairs are evaluated
- **THEN** every stated pass criterion SHALL hold with exact value equality
