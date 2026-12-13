# Spec Delta

## ADDED Requirements

### Requirement: Extended UI IR and control protocol shall synchronize cookies, storage, media queries, scroll, transitions, custom elements, layout queries, clipboard, and binary transfers

`webcompy.ports._remote` SHALL extend the UI IR / JSONL v1 and control message protocol with:
1. **State & Storage Sync**: `["ck", cookie_str]` (cookie write), `["st_set", area, key, value]` and `["st_rm", area, key]` (Web Storage write/remove), `{"type": "storage_listen", "enabled": bool}`, inbound `{"type": "storage_ev", "key": str | None, "new_value": str | None}`, inbound `{"type": "cookie_sync", "cookie": str}`, and inbound `{"type": "media_ev", "prefers_dark": bool, "prefers_reduced_motion": bool}`.
2. **Scroll, Animation & Custom Elements**: `["scroll_mode", "manual"]`, `["scroll_to", x, y, max_attempts, nav_seq]`, `{"type": "raf2", "req_id": int}` -> `{"type": "raf2_done", "req_id": int}`, `["ce_def", name, observed_attrs]`, `["ce_bind", node_id, binding_id, observed_attrs]`, `["ce_unbind", node_id, binding_id]`, and inbound `{"type": "ce_ev", "bid": int, "kind": "mount" | "unmount" | "attr", "name": str | None, "value": str | None}`.
3. **Async DOM Queries & Host Capabilities**: `{"type": "q_style", "req_id": int, "nid": str}` -> `{"type": "q_style_res", "req_id": int, "style": dict}`, `{"type": "q_rect", "req_id": int, "nid": str}` -> `{"type": "q_rect_res", "req_id": int, "rect": BoundingClientRect}`, `{"type": "clipboard_write", "req_id": int, "text": str}` -> `{"type": "clipboard_ack", "req_id": int, "ok": bool, "error": str | None}`, structured-cloned JS `File` arrays (`files`) plus `has_files: bool` on `ev` payloads, and transferable `{"type": "download", "filename": str, "mime_type": str, "buffer": ArrayBuffer}`.

#### Scenario: Pending DOM patches flush automatically before raf2, q_style, q_rect, and scroll_to messages
- **WHEN** `RemoteTransitionPort`, `RemoteDOMPort.query_bounding_client_rect()`, or `RemoteScrollManager` issues `raf2`, `q_style`, `q_rect`, or `scroll_to` immediately after mutating shadow DOM classes or children
- **THEN** `RemoteDOMPort` SHALL flush all queued JSONL `patch` operations prior to transmitting the control message so the main thread measures or animates the updated DOM state

#### Scenario: Structured-clone File handles and transferable download buffers avoid string/base64 encoding
- **WHEN** a `<input type="file">` `change` event arrives on `RemoteDOMPort` or `RemoteHostPort.trigger_download()` sends binary bytes
- **THEN** `RemoteDOMEvent.files` SHALL expose the structured-cloned `File` handles without reading file bytes on the main thread, and `download` SHALL transfer ownership of the `ArrayBuffer` without base64 serialization
