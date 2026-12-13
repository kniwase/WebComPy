# Spec Delta

## MODIFIED Requirements

### Requirement: Transition durations shall resolve from prop, computed styles, or immediate removal, always backed by a timeout

The enter/leave duration SHALL resolve in this order: (1) an explicit `duration` prop in milliseconds when provided; (2) otherwise, the longest duration parsed from the node's computed transition/animation styles in the browser (read synchronously via `TransitionPort.get_computed_style(node)` on main-thread ports, or asynchronously via `await TransitionPort.resolve_computed_style(node)` after flushing `-active`/`-to` classes on `RemoteTransitionPort` when `port.requires_async_computed_style` is `True`); (3) otherwise, zero — the node finalizes immediately and a warning SHALL be logged. Regardless of the source, a timeout SHALL finalize each sequence even if `transitionend`/`animationend` events never arrive. When the duration resolves from computed styles, end events SHALL finalize the sequence only after every counted layer — each layer whose duration plus delay is positive — has delivered an at-target end event for the node; layers with zero duration and zero delay are not counted, and animation layers whose `animation-iteration-count` is `infinite` are not counted (their durations still contribute to the resolved timeout). When the `duration` prop is used, the first at-target end event for the node SHALL finalize early. End-event listeners SHALL be removed upon finalization, and an interrupted sequence whose token is superseded while `resolve_computed_style` is in flight SHALL abort cleanly without mutating newer state.

Computed-style resolution SHALL count each layer's `transition-delay`/`animation-delay` together with its duration using CSS repeat-last semantics when the delay list is shorter than the duration list.

#### Scenario: Explicit duration prop wins
- **WHEN** `Transition({"name": "fade", "duration": 100}, generator)` runs a leave sequence
- **THEN** the node SHALL be removed approximately 100 milliseconds after the leave classes are applied, regardless of computed styles

#### Scenario: Explicit duration prop wins in both runtime modes
- **WHEN** `Transition({"name": "fade", "duration": 100}, generator)` runs a leave sequence in `pyscript` or `micropython-worker` mode
- **THEN** the node SHALL be removed approximately 100 milliseconds after the leave classes are applied without issuing a computed-style query

#### Scenario: Computed-style multi-layer resolution and fallback timeout work across RemoteTransitionPort
- **WHEN** no `duration` prop is given in `micropython-worker` mode and the node's computed styles declare `transition-duration: 400ms, 1000ms`
- **THEN** `RemoteTransitionPort` SHALL flush the `-active`/`-to` class patch, query main-thread `getComputedStyle` via `q_style`, keep the transition classes applied after the first `transitionend`, and finalize only when the second at-target `transitionend` arrives or the `1000ms` fallback timeout elapses

#### Scenario: No applicable CSS removes immediately with a warning
- **WHEN** no `duration` prop is given and the node's computed styles define no transition or animation
- **THEN** the framework SHALL log a warning and finalize the sequence immediately

#### Scenario: Timeout finalizes when end events never fire
- **WHEN** a leave sequence runs with a resolved positive duration but no `transitionend`/`animationend` event is delivered
- **THEN** the timeout SHALL remove the node when the duration elapses

#### Scenario: Finalization waits for all transition layers
- **WHEN** a node's computed styles declare `transition-duration: 400ms, 1000ms` and only the shorter layer's `transitionend` event is delivered
- **THEN** the sequence SHALL keep the transition classes applied
- **AND** SHALL finalize only when the longer layer's end event arrives or the timeout elapses

#### Scenario: Infinite animation layers do not block finalization
- **WHEN** a node's computed styles declare `transition-duration: 400ms` alongside `animation: 1s infinite`, and the `transitionend` event is delivered
- **THEN** the sequence SHALL finalize immediately, without waiting for the never-arriving `animationend`
- **AND** when no end event is delivered, the timeout at the resolved duration (the longer of the two layers) SHALL finalize the sequence

### Requirement: Transition shall honor prefers-reduced-motion

The framework SHALL provide a media-query capability via `MEDIA_QUERY_PORT_KEY` (`BrowserMediaQueryPort` on main-thread PyScript, `RemoteMediaQueryPort` seeded via `boot_app["media"]["prefers_reduced_motion"]` and updated via `media_ev` in `micropython-worker` mode, and `False` on `ServerMediaQueryPort`) to detect `prefers-reduced-motion: reduce`. When reduced motion is preferred, `Transition` SHALL skip class sequences entirely: appearing children SHALL mount immediately without enter classes, and disappearing children SHALL be removed immediately without leave classes.

#### Scenario: Reduced motion skips sequences
- **WHEN** the user's media preference is `prefers-reduced-motion: reduce` and a Transition's child appears and later disappears
- **THEN** the child node SHALL be mounted and removed immediately without any transition classes being applied

#### Scenario: Reduced motion skips sequences in main-thread and hybrid worker modes
- **WHEN** the user's media preference is `prefers-reduced-motion: reduce` (at boot or after a live `media_ev` update) and a `Transition`'s child appears and later disappears
- **THEN** the child node SHALL be mounted and removed immediately without any transition classes being applied

### Requirement: Transition shall warn when the child's computed display prevents transitions from running

When the enter/leave duration resolves from computed styles (no explicit `duration` prop), both `BrowserTransitionPort` and `RemoteTransitionPort` SHALL read the child node's computed `display`. If the computed display is `contents` or `none`, CSS transitions and animations cannot run on the node and no `transitionend`/`animationend` events will fire; the framework SHALL log a warning naming the transition and advising a box-generating display (for a component child, declaring `display="block"` or another box value via the `define_component` display argument). The sequence SHALL still finalize via the timeout fallback without hanging.

#### Scenario: Warning for a layout-transparent component child
- **WHEN** a `Transition` wraps a component whose wrapper computes to `display: contents` (the framework default) and the enter or leave sequence resolves its duration from computed styles
- **THEN** a warning SHALL be logged naming the transition and advising a box-generating display value
- **AND** the sequence SHALL finalize via the timeout fallback without hanging

#### Scenario: No warning for box-generating children
- **WHEN** a `Transition` wraps a child whose computed `display` generates a box (for example a component declared with `display="block"`)
- **THEN** no display warning SHALL be logged
- **AND** the enter/leave class sequence SHALL animate normally

#### Scenario: Warning for a layout-transparent component child in hybrid worker mode
- **WHEN** a `Transition` in `micropython-worker` mode wraps a component whose wrapper computes to `display: contents` and resolves its duration from computed styles
- **THEN** `RemoteTransitionPort` SHALL return `display="contents"` in `q_style_res`, the framework SHALL log a warning naming the transition and advising a box-generating display value, and the sequence SHALL finalize via the timeout fallback without hanging
