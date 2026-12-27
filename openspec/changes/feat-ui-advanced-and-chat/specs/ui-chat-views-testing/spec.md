# ui-chat-views-testing Specification

## Purpose

Verification specification for `ui-chat-views`: maps `REQ-UICHAT-001` through `REQ-UICHAT-004` 1-to-1 to deterministic tier-1 tests covering XSS-safe `ChatMessage`, IME-safe `ChatInput`, smart-scrolling `ChatThread`, and three-namespace parity.

## ADDED Requirements

### Requirement: ChatMessage XSS safety and metadata verification [TEST-UICHAT-001]

- **Traces**: `REQ-UICHAT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role`, normalized unsafe `avatar` scheme neutralization, `data-streaming`, raw text escaping, pre-sanitized `ui.Markdown` delegation
- **Pass-Criteria**: SHALL hold: `data-role`/`data-streaming` match props; raw `<script>` emits zero unescaped elements; `javascript:`/`data:`/`vbscript:` `avatar` URLs (incl. obfuscated) are omitted or neutralized.

#### Scenario: Traced requirement 001 holds

- **WHEN** `ChatMessage` renders across roles with streaming, unsafe/obfuscated `avatar` URLs (`" JaVa\tScRiPt:alert(1)"`), raw `<script>`, and `ui.Markdown` children
- **THEN** attributes, escaping, and safe avatar handling SHALL hold

### Requirement: ChatInput IME safety, auto-grow, and Stop verification [TEST-UICHAT-002]

- **Traces**: `REQ-UICHAT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; IME `isComposing`/`229`, whitespace, streaming `Enter`, `Shift+Enter`, trim/clear, `max_rows`/SSR `rows`, `on_stop`
- **Pass-Criteria**: SHALL hold: IME, whitespace, and streaming `Enter` call `on_submit` zero times; valid `Enter` trims and clears; `max_rows` caps CSR; SSR keeps fixed `rows`; Stop calls `on_stop` once.

#### Scenario: Traced requirement 002 holds

- **WHEN** `ChatInput` handles IME, whitespace, streaming `Enter`, Stop click, valid `Enter`, CSR growth, and SSR render
- **THEN** every stated pass criterion SHALL hold deterministically

### Requirement: ChatThread streaming auto-scroll and cleanup verification [TEST-UICHAT-003]

- **Traces**: `REQ-UICHAT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="log"`, `aria-live="polite"`, `bottom_threshold`, append/in-place growth, scroll-up pause, jump-to-bottom, SSR, cleanup
- **Pass-Criteria**: SHALL hold: `is_pinned` tracks clamped `bottom_threshold`; append and in-place growth auto-scroll only when pinned; SSR performs zero scroll reads; unmount removes listeners/observers.

#### Scenario: Traced requirement 003 holds

- **WHEN** `ChatThread` streams appended and in-place growing messages, scrolls up, jumps to bottom, renders in SSR, and unmounts
- **THEN** attributes, pin behavior, SSR safety, and listener/observer teardown SHALL hold

### Requirement: Chat UI API and three-namespace parity verification [TEST-UICHAT-004]

- **Traces**: `REQ-UICHAT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace identity/separation and `headless-*`/`webcompy-*` tags for all 3 chat components
- **Pass-Criteria**: SHALL hold: all 3 components append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), register `headless-*`/`webcompy-*`, and satisfy 3-namespace parity.

#### Scenario: Traced requirement 004 holds

- **WHEN** `ChatMessage`, `ChatInput`, and `ChatThread` are tested with `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** class ordering, `TypeError` rejection, custom-element tags, and namespace identity SHALL hold exactly
