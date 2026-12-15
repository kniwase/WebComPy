# Spec Delta

## ADDED Requirements

### Requirement: RemoteDOMNode shall automatically request synchronous host preventDefault on dragover and drop listeners

When `RemoteDOMNode.addEventListener(event_type, handler, options_or_capture)` registers a listener whose `event_type` is `"dragover"` or `"drop"`, it SHALL automatically set `EVENT_FLAG_PREVENT_DEFAULT` on the emitted `on` instruction so the MicroPython main-thread renderer calls `event.preventDefault()` synchronously during native DOM event dispatch, enabling HTML5 file drops without navigating the page away.

#### Scenario: Registering dragover and drop listeners sets EVENT_FLAG_PREVENT_DEFAULT
- **WHEN** `node.addEventListener("dragover", on_dragover)` and `node.addEventListener("drop", on_drop)` are called on a `RemoteDOMNode`
- **THEN** both emitted `on` patch instructions SHALL carry the `EVENT_FLAG_PREVENT_DEFAULT` bit in their `flags` integer
