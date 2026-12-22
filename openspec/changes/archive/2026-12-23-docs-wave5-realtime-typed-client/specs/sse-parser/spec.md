# Spec Delta

## ADDED Requirements

### Requirement: An incremental SSE parser shall assemble events across arbitrary chunk boundaries [REQ-SSEPARSE-001]

- **Boundary**: `contract`

The parser SHALL accept arbitrarily split `text/event-stream` chunks and yield events only at a terminating blank line. `event_type` SHALL default to `"message"` and `last_event_id` to `""`; consecutive `data:` lines SHALL join with `\n`; `event:`/`id:` SHALL set type/id, the id SHALL persist until overridden, `:` lines SHALL be ignored, and a trailing unterminated event SHALL NOT be yielded.

#### Scenario: [Contract] Event split across chunks parses identically

- **WHEN** `"data: hello\n\n"` is fed as `"data: he"`, `"llo\n"`, `"\n"`
- **THEN** exactly one event SHALL be yielded with `event_type == "message"` and `data == "hello"`

#### Scenario: [Contract] Multi-line data is joined with newlines

- **WHEN** `"data: a\ndata: b\n\n"` is fed
- **THEN** one event SHALL be yielded with `data == "a\nb"`

#### Scenario: [Contract] Named events and ids

- **WHEN** `"event: status\nid: 7\ndata: ok\n\n"` is fed
- **THEN** one event SHALL be yielded with `event_type == "status"`, `data == "ok"`, and `last_event_id == "7"`

#### Scenario: [Contract] Id persists across events

- **WHEN** `"id: 7\ndata: a\n\ndata: b\n\n"` is fed
- **THEN** the second event SHALL carry `last_event_id == "7"`

#### Scenario: [Contract] Comments are ignored

- **WHEN** `": keepalive\ndata: x\n\n"` is fed
- **THEN** exactly one event SHALL be yielded with `data == "x"`

#### Scenario: [Contract] Trailing incomplete event is discarded at end of input

- **WHEN** `"data: partial"` is fed without a terminating blank line
- **THEN** no event SHALL be yielded

#### Scenario: [Contract] CRLF framing

- **WHEN** `"data: hi\r\n\r\n"` is fed
- **THEN** one event SHALL be yielded with `data == "hi"`

### Requirement: An SSE formatter shall emit frames parseable by the parser [REQ-SSEPARSE-002]

- **Boundary**: `contract`

The formatter SHALL emit blank-line-terminated frames containing an `event:` line only for a non-`"message"` type, an `id:` line only for a non-empty id, and one `data:` line per line of the data value. Feeding an emitted frame to the parser SHALL yield the original event.

#### Scenario: [Contract] Formatter output round-trips through the parser

- **WHEN** a frame is produced for `event_type="item"`, `data="a\nb"`, `id="3"` and fed to the parser
- **THEN** one event SHALL be yielded with `event_type == "item"`, `data == "a\nb"`, and `last_event_id == "3"`

## REMOVED Requirements

### Requirement: An incremental SSE parser shall assemble events across arbitrary chunk boundaries
**Reason**: Refreshed with a REQ-SSEPARSE identifier, a single Boundary, and the wire rules stated within the body limit.
**Migration**: Replaced by REQ-SSEPARSE-001 in the ADDED Requirements of this delta.

### Requirement: An SSE formatter shall emit frames parseable by the parser
**Reason**: Refreshed with a REQ-SSEPARSE identifier and a single Boundary.
**Migration**: Replaced by REQ-SSEPARSE-002 in the ADDED Requirements of this delta.
