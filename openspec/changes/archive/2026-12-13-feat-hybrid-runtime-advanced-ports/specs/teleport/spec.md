# Spec Delta

## ADDED Requirements

### Requirement: Hybrid worker hydration shall snapshot body-level Teleport targets and consume SSR blocks without disturbing host scripts

In `micropython-worker` mode, the Plan Beta `boot_app["body"]` snapshot SHALL capture `document.body` (including `#webcompy-app`, outside-app container elements such as `#modal-root`, and SSR `<!--wc-teleport-block:...-->` ... `<!--wc-teleport-block-end:...-->` comment-delimited blocks) while representing `<script>` and `<template>` host elements as inert nodes (`inert: true`) whose inner script text is omitted from the snapshot and protected from removal or mutation. `TeleportElement` inside `WorkerAppRenderContext` SHALL resolve `"body"` and CSS selector targets against `RemoteDOMPort`, claim and consume its matching SSR `wc-teleport-block` ordinal once without duplicating content, and preserve all non-Teleport sibling nodes and host runtime `<script>` tags.

#### Scenario: Teleport targeting body consumes SSR block once and preserves host MicroPython scripts
- **WHEN** an SSR page containing `<script type="mpy">...</script>`, `<script id="wc-manifest" type="application/json">...</script>`, and a server-emitted `wc-teleport-block` under `<body>` hydrates in `micropython-worker` mode
- **THEN** `Teleport({"to": "body"}, ...)` SHALL claim and replace the `wc-teleport-block` range so the teleported nodes appear under `<body>` exactly once without marker comments
- **AND** all `<script>` elements under `<body>` SHALL remain untouched in place
