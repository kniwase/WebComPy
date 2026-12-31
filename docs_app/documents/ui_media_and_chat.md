---
title: Media & Chat
description: Offline audio/video players and a streaming chat demo built from webcompy.ui components.
---

# Media & Chat

The native media players and chat components from `webcompy.ui` wrap the browser `<audio>` and `<video>` elements and provide a scrolling conversation log, role-scoped message bubbles, and an Enter-to-send composer. All demos on this page run fully offline, including a locally simulated streaming reply.

## Component overview

| Component | Purpose | Key props |
|---|---|---|
| `AudioPlayer` | Native audio playback for URLs or in-memory bytes | `src`, `mime_type`, `controls`, `downloadable`, `filename`, `aria_label` |
| `VideoPlayer` | Native video playback with poster image and text tracks | `src`, `poster`, `tracks`, `controls`, `downloadable`, `aria_label` |
| `ChatThread` | Scrolling, auto-pinning conversation log (`role="log"`) | `aria_label`, `auto_scroll`, `scroll_trigger`, slot: `default` |
| `ChatMessage` | One role-scoped (`user`/`assistant`/`system`) message bubble | `role`, `content`, `markdown`, `name`, `timestamp`, `streaming` |
| `ChatInput` | Composer with Enter-to-send and a streaming Stop action | `on_submit`, `on_stop`, `streaming`, `placeholder`, `aria_label` |

## Live example

Play the synthesized audio tone, inspect the offline video preview, and send a chat message to watch a token-streaming assistant reply that you can stop mid-stream.

## Notes & caveats

- `AudioPlayer` and `VideoPlayer` reject `data:` URIs. Pass bytes (rendered through a `blob:` URL) or a validated URL string; use `downloadable=True` to offer the payload as a download.
- The video demo loads no remote video: `src` is `None`, so the player shows the local SVG poster and WebVTT captions track while staying 100% offline with zero network errors. Attach a local file or an HTTPS/blob stream in your app to play a real video.
- Chat streaming is simulated locally. The streaming task starts only inside the `ChatInput` submit handler, never during setup or server rendering, and is cancelled via `on_stop` or on component destroy.
- Keep completed messages in a reactive list, and drive the in-flight assistant reply from a content signal passed to `ChatMessage` (plus `streaming=is_streaming`), so tokens update the bubble in place; append the finished reply to the list when streaming ends.

## Next steps

- See charts, figures, math, and Markdown in [Charts & Science](/documents/ui/charts-and-science).
- Explore related data display components in [Data](/documents/ui/data).
- Understand headless versus themed layering in the [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
