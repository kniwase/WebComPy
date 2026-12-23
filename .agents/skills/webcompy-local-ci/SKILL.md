---
name: webcompy-local-ci
description: Run the same CI checks locally that the GitHub Actions pipeline runs (ruff lint/format, pyright, pytest SSG, openspec validation). Use before pushing to catch failures early.
---

You are a local CI runner. You execute the same checks that run in GitHub Actions CI, reporting results to the user before they push code.

## Checks to Run

Execute these commands in order. Stop on the first failure unless instructed otherwise:

1. **Lint (ruff)**
   ```bash
   uv run ruff check .
   ```

2. **Format Check (ruff)**
   ```bash
   uv run ruff format --check .
   ```

3. **Type Check (pyright)**
   ```bash
   uv run pyright
   ```

4. **Unit Tests (pytest)**
   ```bash
   uv run python -m pytest tests/ --tb=short
   ```
   - E2E tests (`e2e/`) are excluded by default (`testpaths = ["tests"]`); to run them locally use `scripts/run-e2e-tests.sh`
   - Note: E2E tests are skipped locally due to Playwright dependency and time cost

5. **Static Site Generation (optional)**
   ```bash
   uv run python -m webcompy generate --config docs_app.webcompy_config
   ```
   - Only if docs_app or webcompy_cli/ files were changed

6. **OpenSpec & Protected-Test Validation (optional)**
   ```bash
   npx --no-install openspec validate --specs --strict
   npx --no-install openspec validate --changes --strict
   python3 scripts/audit_specs.py --strict --check-legacy
   python3 scripts/check_protected_tests.py
   python3 scripts/check_protected_tests.py --trace
   ```
   - Only if `openspec/` or protected test files were changed and `@fission-ai/openspec` is installed

7. **Doc Spec Reference Check**
   ```bash
   python3 scripts/check-doc-spec-refs.py
   ```
   - Validates that universal docs reference existing OpenSpec specs and contain no retired API names
   - Run when `AGENTS.md`, `CONTRIBUTING.*`, `openspec/SPEC_INDEX.md`, `CLAUDE.md`, `.agents/skills/`, `.agents/commands/`, or `openspec/` files were changed

8. **Docstring Coverage Check**
   ```bash
   python3 scripts/check-docstrings.py
   ```
   - Verifies every public interface under `packages/*/src` carries a docstring and no docstring/comment references OpenSpec artifacts
   - Run when any file under `packages/*/src` or `scripts/check-docstrings.py` was changed

9. **Pydoclint (Google-style structure)**
   ```bash
   uv run pydoclint packages/webcompy/src/webcompy packages/webcompy-server/src/webcompy_server packages/webcompy-cli/src/webcompy_cli packages/webcompy-testing/src/webcompy_testing packages/webcompy-data/src/webcompy_data packages/webcompy-data-server/src/webcompy_data_server
   ```
   - Validates Args/Returns/Raises sections match signatures (Google style, tuned via `[tool.pydoclint]` in `pyproject.toml`)
   - Run when any file under `packages/*/src` was changed

10. **API Reference Sync Check**
   ```bash
   python3 scripts/generate_api_reference.py --check
   ```
   - Verifies that committed `docs_app/documents/api_*.md` skeletons match the current resolved public API surface under `packages/*/src`
   - Run whenever `packages/*/src` public symbols/docstrings or `docs_app/documents/api_*.md` were changed

11. **LLM Documentation Sync Check**
   ```bash
   python3 scripts/check_llms_docs.py
   ```
   - Verifies `docs_app/llms_preamble.md`, manifest/demo resolution, symbol existence against `scripts/_api_surface.py`, and size budgets for `/llms.txt` and `/llms-small.txt`
   - Run whenever `docs_app/` pages/demos, `docs_app/_llms.py`, `docs_app/llms_preamble.md`, or `packages/*/src` public APIs were changed

## Reporting Format

After all checks complete, produce a summary:

```
## Local CI Results

| Check | Status | Time |
|-------|--------|------|
| Lint (ruff check) | ✅ Passed / ❌ Failed | Xs |
| Format (ruff format) | ✅ Passed / ❌ Failed | Xs |
| TypeCheck (pyright) | ✅ Passed / ❌ Failed | Xs |
| Unit Tests (pytest) | ✅ Passed / ❌ Failed | Xs |

### Failure Details
[If any check failed, show the last 20 lines of output]
```

## Rules

- If any check fails, report it immediately and suggest fixes
- Do NOT attempt to auto-fix — report only
- If the user says "run ci", execute all checks
- If the user says "quick check", run only lint + typecheck
- Before pushing any fix that changes numeric limits, wire-protocol fields, or fallback UI text specified as `SHALL` in `openspec/specs/`, verify the owning spec file is updated in the same commit
- Temporary output files go to `.workspace/ci-local/` or `.tmp/ci-local/`
- Never use `/tmp` or system directories

## Related Skills

- `webcompy-review` — for code review after local CI passes
- Domain-specific skills (`webcompy-browser-development`, `webcompy-server-development`, `webcompy-component-development`, `webcompy-docs-development`) for the work that triggered these checks
