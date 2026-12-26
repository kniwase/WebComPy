# ui-chat-views-testing Specification

## Purpose

Verification specification for `ui-chat-views`: maps `REQ-UICHAT-001` through `REQ-UICHAT-003` 1-to-1 to deterministic tier-1 tests covering XSS-safe `ChatMessage`, IME-safe auto-growing `ChatInput`, `ChatThread` smart auto-scroll/cleanup/SSR, and three-namespace parity.

## ADDED Requirements

### Requirement: ChatMessage role, streaming, and XSS escaping verification [TEST-UICHAT-001]

- **Traces**: `REQ-UICHAT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `user`/`assistant`/`system` `data-role`, `data-streaming`, avatar/timestamp metadata, raw string XSS escaping, sanitized `ui.Markdown` delegation
- **Pass-Criteria**: SHALL hold: `data-role` and `data-streaming` match props, raw string `<script>` content renders escaped with zero executable tags, and Markdown content delegates to sanitized `ui.Markdown`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `ChatMessage` renders across all roles with raw `<script>` strings, sanitized `ui.Markdown`, and `streaming=True`/`False`
- **THEN** attributes, text escaping, and sanitized rendering SHALL satisfy the pass criteria

### Requirement: ChatInput IME guard, auto-grow, and Stop toggle verification [TEST-UICHAT-002]

- **Traces**: `REQ-UICHAT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `Enter` submit, `Shift+Enter` newline, `isComposing=True` and `keyCode=229` suppression, CSR auto-grow & SSR fixed `rows`, `streaming=True` `on_stop`
- **Pass-Criteria**: SHALL hold: `isComposing=True` and `keyCode=229` suppress submit, `Enter` trims and submits, CSR updates textarea height while SSR keeps `rows`, and `streaming=True` triggers `on_stop`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `ChatInput` handles `Enter`, `Shift+Enter`, `isComposing=True`, `keyCode=229`, multiline growth in CSR/SSR, and Stop click while `streaming=True`
- **THEN** callback counts, height/SSR behavior, and IME suppression SHALL hold

### Requirement: ChatThread auto-scroll, cleanup, SSR, and three-namespace parity verification [TEST-UICHAT-003]

- **Traces**: `REQ-UICHAT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="log"`, `bottom_threshold`, append + in-place growth, scroll-up pause, SSR zero scroll reads, unmount cleanup, `cls`/`cls_*` & `class_name` `TypeError`, 3-namespace parity
- **Pass-Criteria**: SHALL hold: `is_pinned` tracks `bottom_threshold`, SSR omits scroll reads, unmount cleans listeners, and all 3 components append `cls`/`cls_*`, reject `class_name` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 003 holds

- **WHEN** `ChatThread` streams appended and in-place growing messages, scrolls up, jumps to bottom, renders in SSR, unmounts, and all 3 components are tested for `cls`/`cls_*`, `class_name` rejection, and exports
- **THEN** auto-scroll state, SSR safety, listener teardown, `cls` pass-through, `TypeError` rejection, and `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) SHALL hold
