# Delta Specification: transition

## REMOVED Requirements

### Requirement: Transition durations shall resolve from prop, computed styles, or immediate removal, always backed by a timeout
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Transition shall honor prefers-reduced-motion
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Transition shall warn when the child's computed display prevents transitions from running
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: Transition durations shall resolve from prop, browser computed styles, or immediate removal with timeout

The enter/leave duration SHALL resolve in this order: (1) an explicit `duration` prop in milliseconds when provided; (2) otherwise, the longest duration parsed from the node's computed transition/animation styles in the browser (read synchronously via `TransitionPort.get_computed_style(node)` on main-thread ports); (3) otherwise, zero — the node finalizes immediately and a warning SHALL be logged. Regardless of the source, a timeout SHALL finalize each sequence even if `transitionend`/`animationend` events never arrive. When the duration resolves from computed styles, end events SHALL finalize the sequence only after every counted layer — each layer whose duration plus delay is positive — has delivered an at-target end event for the node; layers with zero duration and zero delay are not counted because their end events fire before the listeners attach, and animation layers whose `animation-iteration-count` is `infinite` are not counted because their end events never arrive (their durations still contribute to the resolved timeout). When the `duration` prop is used, the first at-target end event for the node SHALL finalize early. End-event listeners SHALL be removed upon finalization.

Computed-style resolution SHALL count each layer's `transition-delay`/`animation-delay` together with its duration, matching when the end event would fire. Consequently a layer with zero duration and a positive delay still yields a positive resolution (no warning), and the sequence holds the node until the timeout finalizes it. When the delay list is shorter than the duration list, CSS repeat-last semantics SHALL apply: the last declared delay is reused for the remaining layers.

#### Scenario: Explicit duration prop wins

- **WHEN** `Transition({"name": "fade", "duration": 100}, generator)` runs a leave sequence
- **THEN** the node SHALL be removed approximately 100 milliseconds after the leave classes are applied, regardless of computed styles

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

### Requirement: Transition shall honor prefers-reduced-motion via BrowserMediaQueryPort

The framework SHALL provide a media-query capability via `MEDIA_QUERY_PORT_KEY` (`BrowserMediaQueryPort` on main-thread PyScript and `False` on `ServerMediaQueryPort`) to detect `prefers-reduced-motion: reduce`. When reduced motion is preferred, `Transition` SHALL skip class sequences entirely: appearing children SHALL mount immediately without enter classes, and disappearing children SHALL be removed immediately without leave classes.

#### Scenario: Reduced motion skips sequences

- **WHEN** the user's media preference is `prefers-reduced-motion: reduce` and a Transition's child appears and later disappears
- **THEN** the child node SHALL be mounted and removed immediately without any transition classes being applied

### Requirement: Transition shall warn when the child's browser computed display prevents transitions

When the enter/leave duration resolves from computed styles (no explicit `duration` prop), `BrowserTransitionPort` SHALL read the child node's computed `display`. If the computed display is `contents` or `none`, CSS transitions and animations cannot run on the node and no `transitionend`/`animationend` events will fire; the framework SHALL log a warning naming the transition and advising a box-generating display (for a component child, declaring `display="block"` or another box value via the `define_component` display argument). The sequence SHALL still finalize via the timeout fallback without hanging.

#### Scenario: Warning for a layout-transparent component child

- **WHEN** a `Transition` wraps a component whose wrapper computes to `display: contents` (the framework default) and the enter or leave sequence resolves its duration from computed styles
- **THEN** a warning SHALL be logged naming the transition and advising a box-generating display value
- **AND** the sequence SHALL finalize via the timeout fallback without hanging

#### Scenario: No warning for box-generating children

- **WHEN** a `Transition` wraps a child whose computed `display` generates a box (for example a component declared with `display="block"`)
- **THEN** no display warning SHALL be logged
- **AND** the enter/leave class sequence SHALL animate normally
