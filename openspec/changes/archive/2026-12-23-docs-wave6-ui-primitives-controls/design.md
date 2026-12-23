# Design Notes: Wave 6 (Batch 6A): Refresh UI Primitives, Composables, Controls, Overlay, and Reactive Dropdown Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- **Align `ui-composables` with `theme-system` (`ThemeManager`)**: `openspec/specs/ui-composables/spec.md` currently claims `ThemeController.set()` updates `<html data-theme>`, contradicting `openspec/specs/theme-system/spec.md` (`The manager SHALL NOT set any data-theme HTML attribute`) and `packages/webcompy/src/webcompy/ui/theme/_manager.py` (which updates `<style data-webcompy-dynamic>` and `webcompy-theme` cookie). Refresh `ui-composables` to match verified `ThemeManager` behavior and clarify `use_theme()` (`ui-composables`) vs `use_toast()` (`ui-overlay`).
- **Boundary between `reactive-dropdown` and `ui-overlay`**: `reactive-dropdown` governs the Signal-driven navbar dropdown pattern (`aria-haspopup="true"`, exclusive navbar display, `RouterLink` close), whereas `ui-overlay` governs the first-party headless/themed `Dropdown` component (`role="menu"`, `aria-haspopup="menu"`, Teleport + Transition). Both specs stay distinct with clear `## Purpose` scoping.
- **Direct main-spec `## Purpose` & cleanup fixes**: Replace placeholder `Purpose: TBD` directly in `openspec/specs/ui-primitives/spec.md` and `openspec/specs/ui-composables/spec.md` (since `openspec` ignores delta `## Purpose` on existing capabilities), and relocate the misplaced `Dropdown` named-slots rule from the end of `ui-overlay`'s `Toast` requirement (`ui-overlay/spec.md:85`) into the `Dropdown` requirement.
