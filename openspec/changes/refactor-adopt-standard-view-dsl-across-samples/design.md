# Design: Standardize All Project Templates, Deployment Blueprints, Live Demos, and Documentation Samples on `webcompy.html` and `with reactive_view:`

## Context

Once `feat-html-expression-dsl`, `feat-reactive-view-block`, and `docs-html-dsl-and-reactive-view` establish the new view syntax and core guides, the remaining documentation markdown pages (out of 89 total under `docs_app/documents/`), 22 live demo apps (16 standalone plus 6 `todo_tutorial` steps), 3 deployment blueprints, the `webcompy init` project template, `docs_app` itself, root READMEs, and `.agents/skills/` still contain `html.DIV({}, ...)` calls. Leaving those untouched would dilute the standard and cause developers and coding agents to copy legacy syntax.

## Key Decisions

1. **Clear Scope Rule Between Standard Usage and Legacy Reference**:
   - **Standard everywhere**: Every runnable starter, blueprint, live demo, README, skill instruction, and documentation snippet outside explicit legacy/template chapters uses `from webcompy.html import ...`, `slot()`, zero-arg/keyword component invocation, `RouterLink[...]`, and `with reactive_view:` (where control flow or derived expressions appear).
   - **Intentional exceptions**:
     1. `basic_template_html.md`, `api_core_template_markdown.md`, `migration_from_jinja2_fastapi.md`, `migration_compatibility_notes.md`, and the `render_template` portion of `_demos/migration_users` retain `render_template(...)` because HTML string templating and Jinja2 migration are their explicit subject.
     2. `basic_elements_events.md` retains one concise "Legacy Uppercase `html.*` Compatibility" subsection documenting `html.DIV({...}, ...)` for existing codebases, and protected unit/acceptance tests specifically verifying `html.DIV`, `switch()`, and `repeat()` remain intact.
2. **DOM & Selector Parity for Live Demos and `docs_app`**:
   - Playwright suites in `e2e/docs/` assert on rendered DOM hierarchy, classes, ARIA attributes, and interactive transitions of `docs_app` and `/_demos/*` iframes. Migrating `docs_app` components and `_demos/*` to `webcompy.html` and `with reactive_view:` preserves exact tag names, CSS classes, scoped styles, and text labels so all existing `e2e/docs/` assertions serve as a regression oracle.
3. **AST Audit Script Guard**:
   - Verify completeness deterministically during migration by scanning `packages/webcompy-cli/src/webcompy_cli/template_data/`, `templates/`, `docs_app/static/_demos/`, `docs_app/components/`, `docs_app/layout/`, `docs_app/templates/`, `README*.md`, and `.agents/skills/` to confirm zero uppercase `html.<UPPER>` calls remain outside intentional compatibility sections.
