# SSE Parser

## Purpose

Defines the framework-internal Server-Sent Events framing codec: an incremental parser that assembles complete events from arbitrarily split `text/event-stream` chunks, and a formatter that emits valid SSE frames. It is the shared building block for fetch-based SSE consumption and for future streaming features.

## Requirements

### Requirement: An incremental SSE parser shall assemble events across arbitrary chunk boundaries [REQ-SSEPARSE-001]

- **Boundary**: `contract`

The parser SHALL split chunks on `\n` (stripping `\r`), strip at most one leading space after `:`, ignore `:` comments and NUL-containing `id:` fields, join `data:` lines with `\n`, yield events only at blank lines when `data:` was seen, default `event_type` to `"message"`, persist `last_event_id`, and discard unterminated trailing events.

#### Scenario: [Contract] Event split across chunks parses identically

- **WHEN** `"data: hello\n\n"` is fed as `"data: he"`, `"llo\n"`, `"\n"`
- **THEN** exactly one event SHALL be yielded with `event_type == "message"` and `data == "hello"`

#### Scenario: [Contract] Multi-line data is joined with newlines

- **WHEN** `"data: a\ndata: b\n\n"` is fed
- **THEN** one event SHALL be yielded with `data == "a\nb"`

#### Scenario: [Contract] Named events and ids

- **WHEN** `"event: status\nid: 7\ndata: ok\n\n"` is fed (and another field includes `id: bad\x00id`)
- **THEN** the valid event SHALL yield `event_type == "status"`, `data == "ok"`, and `last_event_id == "7"`, while NUL-containing `id:` lines SHALL be ignored

#### Scenario: [Contract] Id persists across events

- **WHEN** `"id: 7\ndata: a\n\ndata: b\n\n"` is fed
- **THEN** the second event SHALL carry `last_event_id == "7"`

#### Scenario: [Contract] Comments are ignored

- **WHEN** `": keepalive\ndata: x\n\n"` is fed (or a blank line without prior `data:` is fed)
- **THEN** comments and empty no-data frames SHALL emit no event, and `": keepalive\ndata: x\n\n"` SHALL yield one event with `data == "x"`

#### Scenario: [Contract] Trailing incomplete event is discarded at end of input

- **WHEN** `"data: partial"` is fed without a terminating blank line
- **THEN** no event SHALL be yielded

#### Scenario: [Contract] CRLF framing

- **WHEN** `"data: hi\r\n\r\n"` is fed
- **THEN** one event SHALL be yielded with `data == "hi"`

### Requirement: An SSE formatter shall emit frames parseable by the parser [REQ-SSEPARSE-002]

- **Boundary**: `contract`

The SSE frame formatter accepting `(event_type="message", data="", event_id=None)` SHALL emit blank-line-terminated frames containing an `event:` line only for non-`"message"` types, an `id:` line only for non-empty `event_id`, and one `data:` line per line of `data`. Feeding an emitted frame to the parser SHALL yield the original event.

#### Scenario: [Contract] Formatter output round-trips through the parser

- **WHEN** a frame is produced for `event_type="item"`, `data="a\nb"`, `event_id="3"` and fed to the parser
- **THEN** one event SHALL be yielded with `event_type == "item"`, `data == "a\nb"`, and `last_event_id == "3"`
