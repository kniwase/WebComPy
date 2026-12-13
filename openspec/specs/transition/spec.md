# Transition

## Purpose

WebComPy provides a `Transition` element for CSS-class-driven enter/leave animations of a single conditional child. When a child appears or disappears due to a client-side state change, the framework owns class timing and delayed DOM removal following Vue 3's `<Transition>` class protocol, while users supply plain CSS. Duration resolution, node accounting, sequential replacement, SSR/hydration steady state, and reduced-motion support are specified so that animation never corrupts DOM structure or violates framework invariants.

## Requirements

### Requirement: Transition shall drive a Vue-compatible enter class sequence for appearing children

`Transition({"name": "<prefix>"}, child_generator)` SHALL be a public element exported from `webcompy.elements`, wrapping a generator that returns at most one child element or `None`. When a child appears due to a client-side state change, the framework SHALL mount the child's node, apply the class `{name}-enter-from`, and on the next animation frame replace it with `{name}-enter-active` and `{name}-enter-to`. When the enter duration elapses (end event or timeout, per the duration resolution requirement), the framework SHALL remove all three classes, leaving the node in its steady state. The class names SHALL follow Vue 3's `<Transition>` naming exactly.

#### Scenario: Enter sequence class order

- **WHEN** a Signal toggles from false to true and the Transition's generator yields a child element with `name` set to `fade`
- **THEN** the mounted node SHALL first carry the class `fade-enter-from`
- **AND** on the next animation frame SHALL carry `fade-enter-active` and `fade-enter-to` instead
- **AND** after the enter duration elapses SHALL carry none of the three classes

### Requirement: Transition shall intercept removal and drive a leave class sequence before deleting the node

When the generator stops yielding a child (returns `None`) while a child node exists, the framework SHALL NOT remove the node immediately. It SHALL apply `{name}-leave-from`, on the next animation frame replace it with `{name}-leave-active` and `{name}-leave-to`, keep the node mounted until the leave duration elapses (end event or timeout), and only then remove the node through the standard removal path (including callback-consumer destruction).

#### Scenario: Leave sequence delays removal

- **WHEN** a Signal toggles from true to false while the Transition's child is mounted, with `name` set to `fade`
- **THEN** the node SHALL remain in the document with class `fade-leave-from`, then `fade-leave-active` and `fade-leave-to` on the next animation frame
- **AND** the node SHALL be removed from the document only after the leave duration elapses

#### Scenario: Removing the Transition itself while a child is present

- **WHEN** the Transition element is removed from the tree (e.g. its own condition becomes false) while a child node is mounted
- **THEN** the child node SHALL be removed and its callback consumers destroyed without waiting for a leave sequence, and no orphaned node SHALL remain

### Requirement: Transition durations shall resolve from prop, computed styles, or immediate removal, always backed by a timeout

The enter/leave duration SHALL resolve in this order: (1) an explicit `duration` prop in milliseconds when provided; (2) otherwise, the longest duration parsed from the node's computed transition/animation styles in the browser (read synchronously via `TransitionPort.get_computed_style(node)` on main-thread ports, or asynchronously via `await TransitionPort.resolve_computed_style(node)` after flushing `-active`/`-to` classes on `RemoteTransitionPort` when `port.requires_async_computed_style` is `True`); (3) otherwise, zero — the node finalizes immediately and a warning SHALL be logged. Regardless of the source, a timeout SHALL finalize each sequence even if `transitionend`/`animationend` events never arrive. When the duration resolves from computed styles, end events SHALL finalize the sequence only after every counted layer — each layer whose duration plus delay is positive — has delivered an at-target end event for the node; layers with zero duration and zero delay are not counted because their end events fire before the listeners attach, and animation layers whose `animation-iteration-count` is `infinite` are not counted because their end events never arrive (their durations still contribute to the resolved timeout). When the `duration` prop is used, the first at-target end event for the node SHALL finalize early. End-event listeners SHALL be removed upon finalization, and an interrupted sequence whose token is superseded while `resolve_computed_style` is in flight SHALL abort cleanly without mutating newer state.

Computed-style resolution SHALL count each layer's `transition-delay`/`animation-delay` together with its duration, matching when the end event would fire. Consequently a layer with zero duration and a positive delay still yields a positive resolution (no warning), and the sequence holds the node until the timeout finalizes it. When the delay list is shorter than the duration list, CSS repeat-last semantics SHALL apply: the last declared delay is reused for the remaining layers.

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

### Requirement: Transition shall keep node accounting consistent during sequences

While an enter or leave sequence runs, the Transition SHALL report its occupied node count as if the child were present, so sibling node indices remain valid. When a leave sequence completes and the node is removed, the Transition SHALL report zero occupied nodes and the parent SHALL re-index its children exactly once. During sequences no duplicate or missing sibling positions SHALL occur.

#### Scenario: Siblings stay stable during a leave

- **WHEN** an element tree contains a text node, a Transition with a leaving child, and another text node in sequence
- **THEN** the trailing text node SHALL keep its position while the leave runs
- **AND** after the leave completes, the parent SHALL re-index once and the trailing text node SHALL occupy the position immediately after the Transition's (now empty) slot

### Requirement: Child replacement shall be sequential, and interruption shall clean up

When the generator's result changes from one element to a different element, the old child SHALL complete or be terminated through its leave handling before the new child's enter sequence starts; the two children SHALL NOT occupy the tree simultaneously. When a new child appears while a leave sequence is in progress, the leaving node SHALL be finalized immediately (classes removed, node removed) before the enter sequence starts. When the generator re-yields an element with the same tag as the leaving child while a leave sequence is in progress, the leave SHALL NOT be interrupted: the leaving node SHALL remain mounted until the leave duration elapses, and the re-yielded element SHALL then mount and run its enter sequence. Outside a leave sequence, when the generator result changes between two elements with the same tag, the node SHALL be patched in place without a sequence, and the patched element SHALL call `_render()` so that unmatched new descendants are mounted and patched component lifecycle hooks fire. Signal-driven refresh rendering (both patching and initial mounting of a child) SHALL preserve the deferred-rendering mechanism: `on_after_rendering` hooks collected during the child render SHALL be scheduled via the host port's macro-task scheduler after the refresh's re-indexing, mirroring `SwitchElement._refresh`.

#### Scenario: Replacement leaves then enters

- **WHEN** the generator yields element A and later yields element B without an intervening `None`
- **THEN** element A's leave sequence SHALL run to completion (or interruption per this requirement) before element B's enter sequence starts
- **AND** at no point SHALL both A's and B's nodes occupy the Transition's slot simultaneously

#### Scenario: Same-tag update during leave does not interrupt

- **GIVEN** a Transition whose generator yields a `div` element when either of two signals is true, and the child is leaving because both became false
- **WHEN** the second signal becomes true again while the leave sequence is in progress
- **THEN** the leaving node SHALL remain mounted until the leave duration elapses
- **AND** after the leave completes, the element SHALL mount again and run its enter sequence

#### Scenario: Same-tag patch renders new inner structure

- **WHEN** a Transition's generator re-yields an element with the same tag whose inner structure changed (for example an inner `span` replaced by an `em`)
- **THEN** the node SHALL be patched in place without a sequence
- **AND** the new inner element SHALL appear in the DOM and the replaced one SHALL be removed

### Requirement: Transition shall render the steady state on initial render without an enter sequence

During server-side rendering, static generation, hydration adoption, and the first browser render of the app, a Transition's current child (if any) SHALL be rendered without any transition classes, and no enter sequence SHALL run. Enter sequences SHALL run only for children created by client-side state changes after the initial render.

#### Scenario: SSR output has no transition classes

- **WHEN** a page containing a Transition with a present child is server-rendered
- **THEN** the SSR HTML SHALL contain the child markup without any `{name}-enter-*` or `{name}-leave-*` classes

#### Scenario: Hydrated content does not animate

- **WHEN** the application hydrates with a Transition whose child is already present
- **THEN** the child SHALL appear without an enter sequence

#### Scenario: First browser render does not animate

- **WHEN** a Transition with a present child is part of the initial client-side render of the app (no SSR)
- **THEN** the child SHALL appear without an enter sequence

### Requirement: Transition shall validate the child shape and props

The generator SHALL return either `None` or a single element that owns exactly one real DOM node (`ElementBase`, including `Component` roots). Multi-node shapes (`DynamicElement` subclasses such as `Fragment`, `Teleport`, `switch`, `repeat`, `Suspense`) and non-element shapes (text nodes, signals, raw strings) SHALL raise a framework validation error (`WebComPyException`) when encountered. The `name` prop SHALL be a required non-empty string; the `duration` prop, when provided, SHALL be a non-negative number of milliseconds. Invalid props SHALL raise a framework validation error.

#### Scenario: Invalid child shape is rejected

- **WHEN** a Transition's generator returns a `Fragment` (or another multi-node dynamic element)
- **THEN** rendering or refreshing the Transition SHALL raise `WebComPyException`
- **AND** no partial DOM insertion SHALL occur

#### Scenario: Missing name is rejected

- **WHEN** `Transition({}, generator)` is constructed
- **THEN** construction SHALL raise `WebComPyException`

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

## Limitations

End-event finalization waits for every style-resolved layer to complete by counting end events whose target is the transitioned node; it does not match individual `propertyName`/`animationName` values or event types. When `transition-property` is `all` and multiple durations are declared, browsers fire several end events per duration entry, so the counted total can be reached while the longest layer is still running; the timeout then finalizes the sequence at the resolved duration. An `animation-iteration-count: infinite` animation never delivers `animationend`, so a sequence never finalizes early from such a layer — when the infinite animation is defined on the transition classes themselves, finalization removes the classes and stops the animation (a visible snap); animations defined on the node's steady-state styles are unaffected by class removal. Counting per event type or matching by property is a possible future improvement.

A signal-bound `class` attribute on the transitioned child can clobber transition classes mid-sequence. The attribute updater rewrites the entire `class` string when the bound signal changes, silently removing the `-enter-*`/`-leave-*` classes applied by the Transition. Class manipulation (`_add_classes`/`_remove_classes`) reads and writes the full `class` attribute without knowledge of signal-driven attributes, so users SHOULD NOT bind the transitioned child's `class` to a signal that changes while a sequence is active.
