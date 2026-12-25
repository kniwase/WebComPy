# Proposal: RouterLink `on_click` Hook and HTML `TEXT` Stub Export

## Summary

1. Add an optional `on_click: EventHandler | None = None` side-effect hook parameter to `TypedRouterLink` (`RouterLink`), and replace all 5 silently stripped `attrs={"@click": ...}` usages in the documentation navbar (`docs_app/components/navigation.py`) with `on_click=`.
2. Replace the aliased private import `from webcompy.elements.generators import text as TEXT` in `packages/webcompy/src/webcompy/elements/html/__init__.pyi` with an explicit public `def TEXT(...)` stub declaration, eliminating the `reportAttributeAccessIssue` Pyright warning at `packages/webcompy/src/webcompy/html/__init__.py:88`.

## Motivation

- `TypedRouterLink._generate_attrs()` strips attribute keys starting with `"@"` and never attaches them to `_event_handlers`. As a result, all 5 `RouterLink(..., attrs={..., "@click": lambda _ev: _close_all()})` calls in `docs_app/components/navigation.py` (lines 92, 109, 119, 140, and 149) were silently ignored no-ops; menus only closed due to the document-level outside-click listener.
- Under PEP 484 stub re-export rules, `from webcompy.elements.generators import text as TEXT` is treated as a private import alias rather than a public export, triggering a Pyright warning when `webcompy.html` re-exports `TEXT`.

## Affected Behavior Boundaries

- `api` — `RouterLink` / `TypedRouterLink` constructor signature and behavior; public type stubs for `webcompy.elements.html` and `webcompy.html`.
- `end-user` — Click handling on `RouterLink` inside `docs_app` navigation bar (dropdown menus and mobile nav close directly on link click).

## Known Issues Addressed

None.

## Non-goals

- Supporting navigation cancellation via `ev.defaultPrevented` inside `on_click` (navigation cancellation continues to use existing `before_route_change` route guards).
- Changing or raising on legacy `@`-prefixed keys passed through `RouterLink(..., attrs=...)` (existing stripping behavior stays intact for backward compatibility).
- Adding arbitrary `on_<event>` parameters beyond `on_click` on `TypedRouterLink`.
