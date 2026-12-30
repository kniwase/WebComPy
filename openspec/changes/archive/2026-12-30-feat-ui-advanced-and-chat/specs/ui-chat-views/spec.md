# ui-chat-views Specification

## Purpose

Streaming conversational UI components (`ChatMessage`, `ChatInput`, `ChatThread`) with XSS-safe rendering, IME composition safety, and smart streaming auto-scroll, shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: ChatMessage SHALL render XSS-safe role-scoped message bubbles with metadata and streaming state [REQ-UICHAT-001]

- **Boundary**: `end-user`

`ChatMessage` SHALL accept `role` (`"user"`, `"assistant"`, `"system"`), optional `avatar` (rejecting `javascript:`, `data:`, and `vbscript:` case-insensitively after stripping leading/embedded ASCII whitespace and control chars), `timestamp`, and `streaming`, exposing `data-role`/`data-streaming`, escaping raw text, and delegating Markdown to pre-sanitized `ui.Markdown` (`REQ-UISCI-004`).

#### Scenario: [EndUser] Streaming assistant ChatMessage escapes payloads and validates avatar URL

- **WHEN** `ChatMessage({"role": "assistant", "streaming": True, "avatar": " JaVa\tScRiPt:alert(1)"})` renders raw `<script>alert(1)</script>` or pre-sanitized `ui.Markdown` children
- **THEN** it SHALL expose `data-role="assistant"` and `data-streaming="true"`, emit zero unescaped `<script>` elements, and omit/neutralize obfuscated unsafe `avatar` URLs

### Requirement: ChatInput SHALL guard Enter-to-send against IME composition, auto-grow, and toggle Stop [REQ-UICHAT-002]

- **Boundary**: `end-user`

`ChatInput` SHALL submit non-empty trimmed text on `Enter` (`Shift+Enter` inserts newline), reject whitespace-only input, clear input on submit, suppress `Enter` submit while `streaming=True` or during IME composition (`isComposing` or `keyCode == 229`), auto-grow in CSR capped at `max_rows` (SSR fixed `rows`), and show a Stop button invoking `on_stop` when `streaming=True`.

#### Scenario: [EndUser] Enter during IME, whitespace, or streaming does not submit ChatInput

- **WHEN** a user presses `Enter` with `isComposing=True`, `keyCode=229`, whitespace-only text, or `streaming=True`, then presses `Enter` with `" hello "` while idle
- **THEN** guarded `Enter` events SHALL invoke `on_submit` zero times, the final `Enter` SHALL invoke `on_submit("hello")` once and clear the input, and clicking Stop while streaming SHALL invoke `on_stop` once

### Requirement: ChatThread SHALL implement smart streaming auto-scroll, SSR safety, and teardown [REQ-UICHAT-003]

- **Boundary**: `end-user`

`ChatThread` SHALL render `role="log"` with `aria-label`, `aria-live="polite"`, and `bottom_threshold` (`<= 0` clamped to `0`), tracking `is_pinned` to auto-scroll on message appends and in-place streaming token growth via a CSR growth observer/effect, pausing with jump-to-bottom on scroll-up, performing zero DOM scroll reads in SSR, and tearing down all listeners/observers on unmount.

#### Scenario: [EndUser] ChatThread handles append, in-place streaming growth, scroll-up pause, SSR, and cleanup

- **WHEN** `ChatThread({"bottom_threshold": 0})` streams appended and in-place growing messages, scrolls up, jumps to bottom, renders in SSR, and unmounts
- **THEN** `role="log"` with `aria-label` SHALL render, auto-scroll SHALL track `is_pinned`, SSR SHALL perform zero scroll reads, and unmount SHALL tear down all listeners and observers

### Requirement: Chat UI components SHALL enforce cls hooks and three-namespace parity [REQ-UICHAT-004]

- **Boundary**: `api`

All 3 components (`ChatMessage`, `ChatInput`, `ChatThread`) SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui`.

#### Scenario: [API] All 3 chat components satisfy cls hooks and three-namespace parity

- **WHEN** `ChatMessage`, `ChatInput`, and `ChatThread` render with `TypedDict` `cls`/`cls_*`, receive legacy `class_name`/`class_*`, and are imported from all three namespaces
- **THEN** `cls`/`cls_*` SHALL append after defaults, legacy props SHALL raise `TypeError`, and all 3 SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element tags
