# sse-parser-testing Specification

## Purpose

Verification specification for `sse-parser`: each requirement traces exactly one `REQ-SSEPARSE-*` requirement to deterministic, environment-independent pass criteria at tier-2, exercisable with CPython unit tests feeding fixed chunk sequences and exact frame strings, without timing, network, or browser access.

## Requirements

### Requirement: Incremental SSE parser verification [TEST-SSEPARSE-001]

- **Traces**: `REQ-SSEPARSE-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; split-chunk and CRLF framing, multiline data join, named event and id persistence, NUL id ignore and leading-space strip, comment no-data and trailing partial suppression
- **Pass-Criteria**: SHALL hold: split-chunk, multiline, named, id-persistence, NUL-id ignore, leading-space strip, comment, no-data blank line, trailing-partial, and CRLF inputs yield the expected parsed events and `last_event_id` values.

#### Scenario: Traced requirement 001 holds

- **WHEN** `"data: he"` + `"llo\n"` + `"\n"`, `"data: a\ndata: b\n\n"`, `"event: status\nid: 7\ndata: ok\n\n"`, `"id: 7\ndata: a\n\ndata: b\n\n"`, `": keepalive\ndata: x\n\n"`, `"data: partial"`, and `"data: hi\r\n\r\n"` (plus NUL-id and no-data blank lines) are fed to the parser
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** Exact outputs equal `[("message", "hello", "")]`, `[("message", "a\nb", "")]`, `[("status", "ok", "7")]`, `last_event_id` `["7", "7"]`, one event with `data == "x"`, `[]`, and `[("message", "hi", "")]`.

### Requirement: SSE formatter verification [TEST-SSEPARSE-002]

- **Traces**: `REQ-SSEPARSE-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; non-default event and id frame round-trip, default message frame omits event and id lines
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a frame for `event_type="item"`, `data="a\nb"`, `event_id="3"` parses to `[("item", "a\nb", "3")]`; a frame for default `event_type="message"` with `data="x"` and no `event_id` parses to `[("message", "x", "")]` and contains no `event:` or `id:` line.

#### Scenario: Traced requirement 002 holds

- **WHEN** frames for the listed inputs are produced and fed to the parser
- **THEN** every stated pass criterion SHALL hold with exact value equality
