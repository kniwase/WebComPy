# ui-chat-views Specification

## Purpose

Streaming conversational UI components (`ChatMessage`, `ChatInput`, `ChatThread`) with XSS-safe rendering, IME composition safety, and smart streaming auto-scroll, shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: ChatMessage SHALL render XSS-safe role-scoped message bubbles with metadata and streaming state [REQ-UICHAT-001]

- **Boundary**: `end-user`

`ChatMessage` SHALL accept `role` (`"user"`, `"assistant"`, `"system"`), optional `avatar`, `timestamp`, and `streaming` flag, exposing `data-role` and `data-streaming`, strictly escaping raw string content as text nodes (forbidding raw HTML injection) and delegating Markdown content to sanitized `ui.Markdown` alongside rich child slots.

#### Scenario: [EndUser] Streaming assistant ChatMessage escapes raw string payloads and projects children

- **WHEN** `ChatMessage(role="assistant", streaming=True)` renders raw text containing `<script>alert(1)</script>` or sanitized `ui.Markdown` children
- **THEN** the root SHALL expose `data-role="assistant"` and `data-streaming="true"` and SHALL emit zero unescaped `<script>` elements

### Requirement: ChatInput SHALL guard Enter-to-send against IME composition, auto-grow, and toggle Stop [REQ-UICHAT-002]

- **Boundary**: `end-user`

`ChatInput` SHALL submit non-empty trimmed text on `Enter` (`Shift+Enter` inserts newline), ignore `Enter` while `isComposing` is `True` or `keyCode == 229`, auto-grow textarea height in CSR (falling back to fixed `rows` in SSR), and switch submit to a Stop action invoking `on_stop` when `streaming=True`.

#### Scenario: [EndUser] Enter during IME composition does not submit ChatInput

- **WHEN** a user presses `Enter` with `isComposing=True` or `keyCode=229` in `ChatInput` and then presses `Enter` with `isComposing=False`
- **THEN** IME-guarded `Enter` events SHALL invoke `on_submit` zero times and the final `Enter` SHALL invoke `on_submit` once with trimmed text

#### Scenario: [EndUser] Stop button invokes on_stop while streaming

- **WHEN** `ChatInput(streaming=True, on_stop=stop_cb)` renders and the user clicks the Stop button
- **THEN** `stop_cb` SHALL be invoked once and `on_submit` SHALL NOT be invoked

### Requirement: ChatThread SHALL implement smart streaming auto-scroll, SSR safety, cleanup, and three-namespace parity [REQ-UICHAT-003]

- **Boundary**: `end-user`

`ChatThread` SHALL render `role="log"` with `aria-live="polite"` and configurable `bottom_threshold`, auto-scroll on message appends and in-place token growth while `is_pinned=True`, pause with jump-to-bottom on scroll-up, perform zero DOM scroll reads in SSR, tear down scroll/resize/observer listeners on unmount, and enforce `cls`/`cls_*` (`ClassValue`, `class_name` `TypeError`) and three-namespace exports across all 3 `ui-chat-views` components.

#### Scenario: [EndUser] ChatThread handles append, in-place streaming growth, scroll-up pause, SSR, unmount cleanup, and cls parity

- **WHEN** `ChatThread(bottom_threshold=40)` streams appended and in-place updates, scrolls up, jumps to bottom, renders in SSR, unmounts, and all 3 components are tested for `cls`/`cls_*` and `class_name` rejection
- **THEN** auto-scroll SHALL track `is_pinned`, SSR SHALL perform zero scroll reads, unmount SHALL remove all listeners, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and all 3 components SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`)
