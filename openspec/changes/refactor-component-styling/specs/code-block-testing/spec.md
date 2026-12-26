## ADDED Requirements

### Requirement: CodeBlock cls and part cls_* styling verification [TEST-CODEBLK-011]

- **Traces**: `REQ-CODEBLK-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `cls`/`cls_pre`/`cls_copy` under `copyable=False` and `True`, static/`CssClass`/reactive `ClassValue`, `RenderContext` collection, `class_name` `TypeError`
- **Pass-Criteria**: SHALL hold: `cls` targets `<pre>` or container `<div>` after defaults; `cls_pre`/`cls_copy` target `<pre>`/button; `CssClass` registers; `class_name`/`class_*` raise `TypeError`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `CodeBlock` renders under `copyable=False` and `copyable=True` with static, `CssClass`, and reactive `cls`, `cls_pre`, and `cls_copy`, and with legacy `class_name`
- **THEN** element class lists, reactive updates, `RenderContext` rule collection, and `TypeError` rejection SHALL hold
