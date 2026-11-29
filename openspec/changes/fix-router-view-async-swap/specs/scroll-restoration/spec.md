# Spec Delta

## MODIFIED Requirements

### Requirement: Scroll restoration shall run after rendering with bounded retry for async content

Scroll actions SHALL be scheduled asynchronously (via `HostPort.schedule_macro_task`) so they execute after the navigation's render pass. The outgoing page's `(scrollX, scrollY)` offset SHALL be captured immediately when navigation leaves that route (while the outgoing DOM is still mounted at its actual height and scroll position). When one or more `RouterView` swaps are asynchronously pending for the navigation, scheduling the destination scroll action (scrolling to `(0, 0)` on push or restoring saved `(x, y)` on pop) SHALL wait until the pending `RouterView` swaps commit to the DOM rather than running while the outgoing page is still displayed. When no async swap is pending, the scroll action SHALL be scheduled immediately via macro task as before. When the saved vertical offset still exceeds the scrollable range after swap (e.g. `Suspense` fallback or inner async content loading), restoration SHALL retry on subsequent macro tasks up to a bounded number of attempts (3), after which the position SHALL be clamped to the maximum scrollable offset. If a newer navigation starts before a deferred scroll action runs, the stale scroll action SHALL be superseded and SHALL NOT fire.

#### Scenario: Push navigation defers scroll-to-top until async RouterView swap commits
- **GIVEN** the user has scrolled to `(0, 900)` on page `/a`
- **WHEN** the user navigates via push to `/b` whose component asynchronously loads content in `RouterView`
- **THEN** `/a`'s scroll position `(0, 900)` SHALL be saved before `/a` is replaced
- **AND** `window.scrollTo` SHALL NOT jump to `(0, 0)` while `/a` is still visible during `/b`'s async render
- **AND** once `/b` commits to the DOM, `window.scrollTo(0, 0)` SHALL execute

#### Scenario: Back pop navigation restores full offset after async RouterView swap commits
- **GIVEN** `/a` has a saved position `(0, 1200)` and the user is currently on short page `/b` (scrollable height `400px`)
- **WHEN** the user presses Back to `/a` and `/a` asynchronously loads its Markdown content before swapping
- **THEN** restoration SHALL wait until `/a` commits to the DOM rather than clamping prematurely against `/b`'s height
- **AND** once `/a` commits with height >= `1200px + viewportHeight`, `window.scrollTo(0, 1200)` SHALL apply cleanly

#### Scenario: Restore waits for async content
- **GIVEN** a saved position `(0, 2000)` for `/a`, where `/a` renders async content that initially produces a document only 800px tall
- **WHEN** the user navigates Back to `/a`
- **THEN** restoration SHALL retry while the document is too short
- **AND** once the document reaches sufficient height, the position `(0, 2000)` SHALL be applied

#### Scenario: Bounded retry gives up gracefully
- **GIVEN** a saved position `(0, 2000)` whose target page never grows beyond 800px
- **WHEN** restoration is attempted
- **THEN** after 3 attempts the scroll position SHALL be clamped to the maximum scrollable offset
- **AND** no error SHALL be raised
