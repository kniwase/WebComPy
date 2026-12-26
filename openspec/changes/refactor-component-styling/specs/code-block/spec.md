## ADDED Requirements

### Requirement: CodeBlock SHALL accept cls and part cls_* ClassValue styling hooks [REQ-CODEBLK-011]

- **Boundary**: `api`

`CodeBlock` SHALL accept optional `cls: ClassValue` (applied to `<pre class="code-block">` when `copyable` is false and `<div class="code-block-container">` when true), `cls_pre: ClassValue` (on `<pre class="code-block">`), and `cls_copy: ClassValue` (on `<button class="code-block-copy">` when `copyable` is true). User classes SHALL follow framework defaults, register `CssClass` rules, update reactively, and reject `class_name`/`class_*` with `TypeError`.

#### Scenario: [API] CodeBlock applies rich cls and part cls_* hooks and rejects legacy class_name

- **WHEN** `CodeBlock` renders with `cls=CodeStyles.root`, `cls_pre={"is-compact": compact_sig}`, and `cls_copy=CodeStyles.copy` across `copyable=False` and `copyable=True`, or is called with `class_name="old"`
- **THEN** user classes SHALL follow `"code-block"`, `"code-block-container"`, and `"code-block-copy"` respectively (updating reactively and registering `CssClass` rules), while `class_name` SHALL raise `TypeError`
