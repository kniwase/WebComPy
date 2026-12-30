# Proposal: Advanced Navigation/Input Controls and Streaming Chat UI Suite

## Why

Completing the `webcompy.ui` standard component suite requires two final families common in analytical workbenches and LLM/AI applications: (1) advanced navigation and input controls (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`); and (2) streaming conversational UI primitives (`ChatMessage`, `ChatInput`, `ChatThread`) with IME composition safety (`isComposing` and `keyCode == 229`), XSS-safe content rendering (backed by pre-sanitized `ui.Markdown`), and smart streaming auto-scroll.

## What Changes

- **Advanced controls (three-namespace headless + themed pairs using `TypedDict` props and `cls`/`cls_*` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`)**:
  - `Combobox`: Searchable single- and multi-select (`role="combobox"`/`listbox`) inheriting `ui-overlay` invariants (`Teleport(to="body")`, `placement`/`align`, `positioning="anchor"|"none"`, hydration-stable `aria-controls`/`aria-activedescendant` omitted while closed, `aria-expanded`, capture-phase outside-click & scroll/resize listener teardown with real phase check at `tier-2`), reusing `Chip` for selected tags and supporting `client` and `external` search modes.
  - `RangeSlider`: Dual-thumb `[low, high]` numeric range slider with `[min, max]` and non-crossing thumb clamping, overlapping-thumb access at `low == high`, and `min >= max` `ValueError`.
  - `TreeView`: Hierarchical `role="tree"`/`treeitem` explorer with expand/collapse, selection, arrow/Home/End navigation, and empty-tree handling.
  - `Breadcrumb`: Semantic `<nav aria-label="Breadcrumb">` trail with `aria-current="page"`, handling empty and single-item trails.
  - `Stepper`: Multi-step progress indicator (`completed`, `active`, `upcoming`, `error`) ignoring clicks on disabled steps.
  - `CodeInput`: Monospace code input with accurate line-number gutter, configurable `Tab` indentation, and `Escape` focus-escape (WCAG 2.1.2).
- **Streaming Chat UI suite (three-namespace headless + themed pairs using `TypedDict` props and `cls`/`cls_*`)**:
  - `ChatMessage`: Role-typed message bubble (`user`, `assistant`, `system`) with safe-scheme `avatar` URL validation, timestamp, XSS-safe text escaping / pre-sanitized `ui.Markdown` delegation, and streaming indicator.
  - `ChatInput`: Auto-growing multiline composer (capped by `max_rows`, SSR fixed `rows`) with Enter-to-send / Shift+Enter newline, whitespace-only rejection, `Enter` suppressed while `streaming=True`, input cleared on submit, IME `isComposing` / `keyCode == 229` guard, and Send/Stop toggle.
  - `ChatThread`: Chronological thread container (`role="log"`, `aria-label`, `aria-live="polite"`) with `bottom_threshold` (`<= 0` clamped/exact), reactive streaming auto-scroll for appends and in-place token growth, SSR safety, and listener/observer teardown on unmount.

## Behavior Boundaries Affected

- `api`: Adds `Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`, `ChatMessage`, `ChatInput`, and `ChatThread` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (`cls`/`cls_*`, `class_name`/`class_*` `TypeError`).
- `end-user`: Enables keyboard-accessible searchable multi-select, dual-thumb range filtering, tree browsing, WCAG-compliant code entry, CJK-safe chat composition, XSS-safe chat messages, and non-jarring streaming auto-scroll.

## Non-goals

- Embedding a full AST/LSP code editor (e.g., CodeMirror/Monaco) inside `CodeInput`.
- Implementing LLM API clients or backend streaming protocols inside `webcompy.ui`.
- `FormField` / `Field` binding integration on `Combobox`, `RangeSlider`, and `CodeInput` (these controls bind raw `Signal` values directly in this change).
