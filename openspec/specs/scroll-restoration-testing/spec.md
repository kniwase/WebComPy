# scroll-restoration-testing Specification

## Purpose

Verification specification for `scroll-restoration`: each requirement traces exactly one `REQ-SCROLL-*` requirement to deterministic pass criteria. Both checks are `tier-2` because the traced behavior requires a real browser window, history traversal, and real document heights. No pass criterion uses a wall-clock threshold; bounded retries are expressed as attempt counts.

## Requirements

### Requirement: Default scroll management verification [TEST-SCROLL-001]

- **Traces**: `REQ-SCROLL-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; manual `history.scrollRestoration` startup, push scroll-to-top, Back and Forward saved-position restore, unsaved path scroll-to-top, opt-out and SSR zero scroll operations
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `history.scrollRestoration` equals `"manual"` after startup; push ends at `(0, 0)`; Back/Forward restores the position saved at the most recent departure or `(0, 0)` when none was saved; opt-out (`scroll_restoration=False`) and server rendering perform zero scroll writes, saves, restores, or manager creation.

#### Scenario: Traced requirement 001 holds

- **WHEN** in a real browser the user scrolls on `/a`, pushes to `/b`, presses Back to `/a`, and traverses to a path with no saved position, and the app also runs with `scroll_restoration=False` and is server-rendered
- **THEN** scroll positions SHALL equal `(0, 0)` after push, the exact saved `(0, 1200)` after Back, and `(0, 0)` for the unsaved path, with zero scroll writes in the opt-out and server-rendered runs

### Requirement: Post-render bounded-retry scheduling verification [TEST-SCROLL-002]

- **Traces**: `REQ-SCROLL-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; departure position capture, pending `RouterView` swap deferral, bounded three-attempt retry, maximum-offset clamp without error, superseded scroll suppression
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the outgoing position is captured at departure; no scroll executes while `RouterView` swaps are pending, then executes after they settle or on the next macro task; an out-of-range offset is retried up to `3` attempts and clamped to `max(0, scrollHeight - innerHeight)` with no error; a superseded scroll SHALL NOT execute.

#### Scenario: Traced requirement 002 holds

- **WHEN** a push navigation awaits an async `RouterView` swap, a Back restoration targets `(0, 2000)` on a document shorter than the offset plus viewport through `3` retry attempts, and a newer navigation supersedes a deferred scroll
- **THEN** no scroll SHALL execute before the swaps settle, the final position SHALL equal the clamped maximum offset, and the superseded scroll SHALL NOT execute
