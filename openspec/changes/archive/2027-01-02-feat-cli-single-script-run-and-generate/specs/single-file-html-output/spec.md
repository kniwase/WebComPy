## ADDED Requirements

### Requirement: Single-script single-file HTML output path resolution and CWD safety [REQ-SINGLEHTML-008]

- **Boundary**: `api`

Project-mode `single_file=True` builds SHALL keep emitting `<dist>/index.html`. Single-script `single_file=True` builds SHALL emit `./<stem>.html` relative to CWD by default (without creating `dist/`), support `--out <file.html>` (creating parent directories without deleting sibling files), support `--dist <dir>` emitting `./<dir>/index.html`, and honor PEP 723 `[tool.webcompy]` with CLI precedence.

#### Scenario: [API] Single-script single-file HTML writes only the target file

- **WHEN** `webcompy generate app.py --single-file` runs in a directory containing an unrelated file
- **THEN** `./app.html` SHALL be emitted as a self-contained single-file HTML page, `./dist` SHALL NOT exist, and the unrelated file SHALL remain unchanged

#### Scenario: [API] Single-script --out and --dist overrides produce expected HTML paths

- **WHEN** `webcompy generate app.py --single-file --out reports/out.html` runs
- **THEN** only `./reports/out.html` SHALL be written and existing files in `reports/` SHALL remain unchanged
- **WHEN** `webcompy generate app.py --single-file --dist public` runs
- **THEN** `./public/index.html` SHALL be written
