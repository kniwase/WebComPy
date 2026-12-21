# Delta Specification: scroll-restoration

## REMOVED Requirements

### Requirement: The framework shall manage window scroll position across client-side navigations by default
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Scroll restoration shall run after rendering with bounded retry for async content
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: The framework shall manage window scroll position via BrowserScrollManager by default

In the browser (`pyscript` via `BrowserScrollManager`), the framework SHALL set `history.scrollRestoration = "manual"` at startup and manage window scroll position itself. On a push navigation (new history entry: `RouterLink` activation or programmatic path change), the framework SHALL scroll the window to `(0, 0)` after the navigation renders. On a pop navigation (history traversal: Back/Forward), the framework SHALL save the outgoing page's `(scrollX, scrollY)` position at every navigation and, after the destination renders, restore the destination's previously saved position when one exists, scrolling to `(0, 0)` otherwise.

The behavior SHALL be enabled by default and SHALL be disabled entirely (including the `scrollRestoration` mutation) via `WebComPyAppConfig.scroll_restoration = False`. Server-side rendering and static generation SHALL perform no scroll operations.

#### Scenario: New navigation scrolls to top
- **GIVEN** the user has scrolled down on page `/a`
- **WHEN** the user clicks a `RouterLink` to `/b`
- **THEN** after `/b` renders, the window scroll position SHALL be `(0, 0)`

#### Scenario: Back restores saved position
- **GIVEN** the user scrolled to position `(0, 1200)` on `/a`, then navigated to `/b`
- **WHEN** the user presses the browser Back button
- **THEN** after `/a` re-renders, the window scroll position SHALL be restored to `(0, 1200)`

#### Scenario: First visit via Back/Forward scrolls to top
- **WHEN** a pop navigation arrives at a path with no saved position
- **THEN** the window SHALL scroll to the top

#### Scenario: Outgoing position saved on every navigation
- **GIVEN** the user navigated `/a` → `/b` → Back to `/a` → `/c`
- **WHEN** the user later returns to `/a` via history traversal
- **THEN** the position saved at the most recent departure from `/a` SHALL be restored

#### Scenario: Opt-out disables all behavior
- **GIVEN** `WebComPyAppConfig(scroll_restoration=False)`
- **WHEN** an app runs with `WebComPyAppConfig(scroll_restoration=False)`
- **THEN** the framework SHALL NOT set `history.scrollRestoration`
- **AND** SHALL NOT save or restore any scroll position

#### Scenario: SSR performs no scroll operations
- **WHEN** a page is server-rendered or statically generated
- **THEN** no scroll API SHALL be accessed and no scroll manager SHALL be created

### Requirement: BrowserScrollManager scroll restoration shall run after rendering with bounded retry

Scroll actions SHALL be scheduled after the navigation's render pass (via `HostPort.schedule_macro_task` on `BrowserScrollManager`). The outgoing page's `(scrollX, scrollY)` offset SHALL be captured immediately when navigation leaves that route (while the outgoing DOM is still mounted at its actual height and scroll position). When one or more `RouterView` swaps are asynchronously pending for the navigation, scheduling the destination scroll action (scrolling to `(0, 0)` on push or restoring saved `(x, y)` on pop) SHALL wait until the pending `RouterView` swaps commit to the DOM rather than running while the outgoing page is still displayed. When no async swap is pending, the scroll action SHALL be scheduled immediately via macro task as before. When the saved vertical offset still exceeds the scrollable range after swap (e.g. `Suspense` fallback or inner async content loading), restoration SHALL retry on subsequent macro tasks up to `3` attempts on `BrowserScrollManager`, after which the position SHALL be clamped to the maximum scrollable offset (`max(0, scrollHeight - innerHeight)`). If a newer navigation starts before a deferred scroll action runs, the stale scroll action SHALL be superseded and SHALL NOT fire.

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
- **THEN** after `3` retry attempts on `BrowserScrollManager` the scroll position SHALL be clamped to the maximum scrollable offset
- **AND** no error SHALL be raised
