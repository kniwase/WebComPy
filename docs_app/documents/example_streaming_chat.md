---
title: Streaming Chat Assistant
description: Offline chat demo with StatusBox progress, token streaming, Stop cancellation, copyable code, and thumbs feedback.
---

# Streaming Chat Assistant

This example is a complete, offline chat assistant built from `ChatThread`, `ChatMessage`, `ChatInput`, `StatusBox`, and `Feedback`. Send a message or pick a preset prompt to watch a status sequence run, a Markdown reply stream in token by token, and a copyable Python snippet arrive with the finished answer — with no network calls at any point.

## What this demonstrates

- **Status before streaming**: Submitting a prompt appends the user message, then drives `StatusBox` from `state="running"` with the label “Searching docs...” to “Drafting response...” and finally `state="complete"` with the full steps list (`Searching docs...`, `Drafting response...`, `Response complete`).
- **Token streaming with Markdown**: An `asyncio` task appends one chunk at a time to a signal-backed streaming `ChatMessage`; the reply is rendered through `Markdown` with `code_blocks=True` and `copyable_code_blocks=True`, so the fenced Python block gets copy controls, and a `CopyButton` in the message footer copies the full response.
- **Clean cancellation**: The composer’s Stop button (`ChatInput(on_stop=...)`) cancels the active task, closes a not-yet-started scheduled coroutine, marks the partial reply complete with a “Streaming stopped.” note, and resets the streaming flag. The same cleanup runs from `on_before_destroy`, and a generation counter stops a cancelled task from clobbering a newer turn.
- **Per-message feedback**: Every finished assistant response carries `Feedback(variant="thumbs", clearable=True)` bound to its own per-message signal. Ratings are recorded by message id in component-scoped state and summarized reactively as “Helpful: N | Needs work: M”.
- **One-click presets**: Preset prompts are themed `Button` components whose `on_click` handlers submit immediately. (`Chip` is a non-interactive label with only an optional remove action, so it cannot send a prompt on its own.)

## Key mechanisms and how to adapt

1. **Schedule work only from handlers**: Never start a task during component setup. Create the streaming coroutine inside the submit/preset handler and hand it to the injected async scheduler (`scheduler.schedule(coro)`), falling back to `asyncio.create_task(...)` when no scheduler is present. This keeps server rendering and `TestRenderer` safe: nothing runs until a user actually sends a message.
2. **Swap the local draft for a real assistant**: Replace `_draft_reply(prompt)` with your own token source — an HTTP stream, a worker, or a local function — while keeping the chunk loop (`await asyncio.sleep(...)` between chunks, then write the accumulated text to the streaming signal). The `StatusBox` labels and steps stay the same, so users still see searching → drafting → complete.
3. **Keep the generation guard when adding concurrency**: If you allow interrupt-and-replace turns, increment a generation counter on Stop and on each new submit, capture it in the streaming coroutine, and only let the matching generation finish a message or clear the task refs. Also close scheduled-but-not-started coroutines when cancelling through a queued scheduler.
4. **Persist ratings where you need them**: The demo keeps one `Signal` per message id in a component-scoped dict and bumps a version signal to refresh the summary. To persist ratings, write from the `Feedback(on_change=...)` callback to your API or local store using the same message id, and re-seed the dict from stored values on load.

## Next steps

- See the chat primitives in isolation — thread, message, composer, and streaming/cancel patterns — in [Media & Chat](/documents/ui/media-and-chat).
- Reuse the thumbs control and summary readout pattern from [Disclosure](/documents/ui/disclosure), and the `StatusBox` step list from [Data](/documents/ui/data).
- Replace the local draft with a data-backed assistant using the patterns in the [Analytics Workbench example](/documents/examples/analytics-workbench).
- Check the exact props for every component used here in the [UI API reference](/documents/api/ui).
