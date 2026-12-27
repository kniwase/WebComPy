## MODIFIED Requirements

### Requirement: Protected test layers enforce public-API isolation and spec tagging [INV-TESTPATH-011]

- **Boundary**: `contract`
- **Scope**: `tests/`, `docs_app/`, `e2e/`, `scripts/`, `templates/`, `runtime/tests/`, `pyproject.toml`

Protected suites SHALL forbid skips, xfails, `.todo`, `.only`, `# type: ignore`, `# ty: ignore`, `# pyright: ignore`, `@ts-ignore`, `@ts-expect-error`. Acceptance SHALL avoid mocks, `sleep(`, private `getattr`/`setattr`, and carry `@pytest.mark.spec`; runtime SHALL carry `TEST-*`; all Python SHALL pass `uv run ty check`.

#### Scenario: [Contract] Protected test layers pass type checking and marker resolution

- **WHEN** `uv run ty check` and protected-test validation run over the repository
- **THEN** all repository Python code (packages, every test layer, documentation app, E2E suites, scripts, and templates) SHALL type-check with zero errors and zero warnings, protected Python tests SHALL contain no `# type: ignore`, `# ty: ignore`, or `# pyright: ignore` comments, and every acceptance, invariant, and runtime test SHALL resolve to a valid registered spec ID
