## ADDED Requirements

### Requirement: Single-script single-file HTML output path and safety verification [TEST-SINGLEHTML-008]

- **Traces**: `REQ-SINGLEHTML-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; project `<dist>/index.html`, script default `./<stem>.html`, `--out`, `--dist`, PEP 723 precedence, sibling safety
- **Pass-Criteria**: SHALL hold: project mode emits `<dist>/index.html`, script default emits only `./<stem>.html`, `--out` keeps siblings, `--dist` emits `./public/index.html`, and HTML inlines runtime with no `<script src=`.

#### Scenario: Traced requirement 008 holds

- **WHEN** single-file generation runs for project mode and single-script default, `--out`, `--dist`, and `[tool.webcompy]` configurations
- **THEN** emitted file paths, intact sibling contents, and inline HTML markers SHALL match the stated values exactly
