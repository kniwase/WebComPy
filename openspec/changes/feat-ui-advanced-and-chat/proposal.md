# Proposal: Advanced Navigation/Input Controls and Streaming Chat UI Suite

## Why

Completing the `webcompy.ui` standard component suite requires two final families common in analytical workbenches and LLM/AI applications: (1) advanced navigation and input controls (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`); and (2) streaming conversational UI primitives (`ChatMessage`, `ChatInput`, `ChatThread`) with IME composition safety (`isComposing` and `keyCode == 229`), XSS-safe content rendering, and smart streaming auto-scroll.

## What Changes

- **Advanced controls (three-namespace headless + themed pairs across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`)**:
  - `Combobox`: Searchable single- and multi-select (`role="combobox"`/`listbox`) inheriting `ui-overlay` invariants (`Teleport`, `positioning="anchor"|"none"`, hydration-stable `aria-controls`/`aria-activedescendant`, `aria-expanded`, capture-phase outside-click & scroll/resize listener teardown), reusing `Chip` for selected tags and supporting `client` and `external` search modes.
  - `RangeSlider`: Dual-thumb `[low, high]` numeric range slider with non-crossing thumb clamping and keyboard arrow controls.
  - `TreeView`: Hierarchical `role="tree"`/`treeitem` explorer with expand/collapse, selection, and arrow-key navigation.
  - `Breadcrumb`: Semantic `<nav aria-label="Breadcrumb">` trail with `aria-current="page"`.
  - `Stepper`: Multi-step progress indicator (`completed`, `active`, `upcoming`, `error`).
  - `CodeInput`: Monospace code input with optional line numbers and Tab indentation.
- **Streaming Chat UI suite (three-namespace headless + themed pairs)**:
  - `ChatMessage`: Role-typed message bubble (`user`, `assistant`, `system`) with avatar, timestamp, XSS-safe text escaping / sanitized `ui.Markdown` delegation, and streaming indicator.
  - `ChatInput`: Auto-growing multiline composer (with SSR fallback) with Enter-to-send / Shift+Enter newline, IME `isComposing` / `keyCode == 229` guard, and Send/Stop toggle during active streaming.
  - `ChatThread`: Chronological thread container (`role="log"`, `aria-live="polite"`) with configurable `bottom_threshold`, smart streaming auto-scroll for both message appends and in-place token growth, SSR safety, and listener/observer teardown on unmount.

## Behavior Boundaries Affected

- `api`: Adds `Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`, `ChatMessage`, `ChatInput`, and `ChatThread` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
- `end-user`: Enables keyboard-accessible searchable multi-select, dual-thumb range filtering, tree browsing, CJK-safe chat composition, XSS-safe chat messages, and non-jarring streaming auto-scroll.

## Non-goals

- Embedding a full AST/LSP code editor (e.g., CodeMirror/Monaco) inside `CodeInput`.
- Implementing LLM API clients or backend streaming protocols inside `webcompy.ui`.
- `FormField` / `Field` binding integration on `Combobox`, `RangeSlider`, and `CodeInput` (these controls bind raw `Signal` values directly in this change).
