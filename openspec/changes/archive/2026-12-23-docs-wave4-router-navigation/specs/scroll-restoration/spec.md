# Spec Delta
## ADDED Requirements

### Requirement: The framework shall manage window scroll position via BrowserScrollManager by default [REQ-SCROLL-001]

- **Boundary**: `end-user`

In the browser main context, the framework SHALL set `history.scrollRestoration` to `"manual"` at startup. It SHALL save the outgoing position on every navigation, scroll to `(0, 0)` after rendering on push, and on Back/Forward restore the saved destination position or `(0, 0)`. `scroll_restoration=False` SHALL disable this behavior, and server rendering SHALL perform no scroll operations.

#### Scenario: [EndUser] New navigation scrolls to top

- **GIVEN** the user has scrolled down on page `/a`
- **WHEN** the user clicks a `RouterLink` to `/b`
- **THEN** after `/b` renders, the window scroll position SHALL be `(0, 0)`

#### Scenario: [EndUser] Back restores saved position

- **GIVEN** the user scrolled to `(0, 1200)` on `/a`, then navigated to `/b`
- **WHEN** the user presses the browser Back button
- **THEN** after `/a` re-renders, the window scroll position SHALL be restored to `(0, 1200)`

#### Scenario: [EndUser] First visit via Back/Forward scrolls to top

- **WHEN** a pop navigation arrives at a path with no saved position
- **THEN** the window scroll position SHALL be `(0, 0)`

#### Scenario: [EndUser] Outgoing position saved on every navigation

- **GIVEN** the user navigated `/a` → `/b` → Back to `/a` → `/c`
- **WHEN** the user later returns to `/a` via history traversal
- **THEN** the position saved at the most recent departure from `/a` SHALL be restored

#### Scenario: [EndUser] Opt-out disables all behavior

- **WHEN** an app runs with `WebComPyAppConfig(scroll_restoration=False)`
- **THEN** the framework SHALL NOT set `history.scrollRestoration`
- **AND** the framework SHALL NOT save or restore any scroll position

#### Scenario: [EndUser] SSR performs no scroll operations

- **WHEN** a page is server-rendered or statically generated
- **THEN** no scroll API SHALL be accessed and no scroll manager SHALL be created

### Requirement: BrowserScrollManager scroll restoration shall run after rendering with bounded retry [REQ-SCROLL-002]

- **Boundary**: `contract`

Scroll actions SHALL run as macro tasks after rendering, capturing the outgoing position at departure. With `RouterView` swaps pending, the action SHALL wait until they settle; otherwise it SHALL run at the next macro task. An offset beyond the scrollable range SHALL be retried up to `3` attempts, then clamped to `max(0, scrollHeight - innerHeight)`; a superseded action SHALL NOT run.

#### Scenario: [Contract] Push navigation defers scroll-to-top until async RouterView swap commits

- **GIVEN** the user has scrolled to `(0, 900)` on page `/a`
- **WHEN** the user navigates via push to `/b`, whose component asynchronously loads content in `RouterView`
- **THEN** `/a`'s scroll position `(0, 900)` SHALL be saved before `/a` is replaced
- **AND** `window.scrollTo` SHALL NOT jump to `(0, 0)` while `/a` is still visible during `/b`'s async render
- **AND** once `/b` commits to the DOM, `window.scrollTo(0, 0)` SHALL execute

#### Scenario: [Contract] Back pop navigation restores full offset after async RouterView swap commits

- **GIVEN** `/a` has a saved position `(0, 1200)` and the user is on short page `/b` (scrollable height `400px`)
- **WHEN** the user presses Back to `/a`, which asynchronously loads its content before swapping
- **THEN** restoration SHALL wait until `/a` commits to the DOM rather than clamping against `/b`'s height
- **AND** once `/a` commits with height at least `1200px` plus the viewport height, `window.scrollTo(0, 1200)` SHALL apply

#### Scenario: [Contract] Restore waits for async content

- **GIVEN** a saved position `(0, 2000)` for `/a`, where `/a` initially renders a document only `800px` tall
- **WHEN** the user navigates Back to `/a`
- **THEN** restoration SHALL retry while the document is too short
- **AND** once the document reaches sufficient height, the position `(0, 2000)` SHALL be applied

#### Scenario: [Contract] Bounded retry gives up

- **GIVEN** a saved position `(0, 2000)` whose target page never grows beyond `800px`
- **WHEN** restoration is attempted
- **THEN** after `3` retry attempts, the scroll position SHALL be clamped to the maximum scrollable offset
- **AND** no error SHALL be raised

## REMOVED Requirements

### Requirement: The framework shall manage window scroll position via BrowserScrollManager by default
**Reason**: Refreshed with a REQ-SCROLL identifier, a single `end-user` Boundary, browser-main-context wording, and a compressed body.
**Migration**: Replaced by REQ-SCROLL-001 in the ADDED Requirements of this delta.

### Requirement: BrowserScrollManager scroll restoration shall run after rendering with bounded retry
**Reason**: Refreshed with a REQ-SCROLL identifier, a single `contract` Boundary, and a compressed body; vague modifiers removed.
**Migration**: Replaced by REQ-SCROLL-002 in the ADDED Requirements of this delta.
