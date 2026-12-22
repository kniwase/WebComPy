# render-context-invariants Specification

## Purpose

Permanent implementation invariants for render-context activation in WebComPy: ContextVar-scoped active contexts unwind on disposal, module-level browser fallbacks are saved and restored around live-client contexts, signal tracking state is isolated per async task, and router, component-store, and DI state are owned per context. Private symbols and source paths appear only in Scope lines here.

## Requirements

### Requirement: ContextVar-scoped active context unwinds on disposal [INV-CTX-001]

- **Boundary**: `contract`
- **Scope**: `webcompy/app/_render_context.py` (`_active_app_context`, `WebComPyApp._render_context_cv`, `_active_di_scope`), saved previous values and tokens

Construction SHALL save each active-context ContextVar's previous value and token; disposal SHALL reset or re-set each, walking past disposed contexts to the next live one, so no disposed context remains active.

#### Scenario: [Contract] Out-of-order disposal restores the surviving context

- **WHEN** two contexts are created sequentially and disposed in either order
- **THEN** each ContextVar SHALL resolve to the surviving live context or its saved previous value
- **AND** no variable SHALL continue to reference a disposed context

### Requirement: Module-level browser fallbacks are saved and restored across disposal [INV-CTX-002]

- **Boundary**: `contract`
- **Scope**: `_app_di_scope` (`webcompy/di/_scope.py:13`), `_app_instance` (`webcompy/components/_component.py:36`), `RenderContext` save/restore in `webcompy/app/_render_context.py`

Live-client construction SHALL save the current fallback instance and DI scope and install its own; disposal SHALL restore the saved pair only if still current, walking past disposed contexts, leaving a survivor's fallback unchanged.

#### Scenario: [Contract] Overlapping live contexts keep a working fallback

- **WHEN** two live-client contexts overlap and a host callback fires, then either context is disposed
- **THEN** callback resolution SHALL use the current live context while one survives
- **AND** after the last live disposal both fallbacks SHALL be cleared to their saved previous values

### Requirement: Signal consumer and notification state is isolated with a browser fallback [INV-CTX-003]

- **Boundary**: `contract`
- **Scope**: `webcompy/signal/_graph.py` (`_active_consumer_cv`, `_active_consumer_global`, `_in_notification_phase_cv`, `_in_notification_phase_global`, `_epoch`)

Signal reads SHALL resolve the active consumer from its ContextVar first and fall back to the module global when unset; notification phase SHALL follow the same rule. The signal epoch SHALL increase monotonically and SHALL NOT be reset on disposal.

#### Scenario: [Contract] Async tasks isolate tracking while host callbacks still track

- **WHEN** two async tasks track consumers concurrently and a host callback runs with no ContextVar value set
- **THEN** each task SHALL retain its own consumer and notification state
- **AND** the callback SHALL still record dependency tracking through the module global

### Requirement: Router, component store, and DI scope state is owned per context [INV-CTX-004]

- **Boundary**: `contract`
- **Scope**: `webcompy/app/_render_context.py` (`Router._clone_for_request`, `ComponentStore`, `DIScope`, `AppDocumentRoot`)

Each context SHALL own a distinct DI scope, component store, cloned router, and document root; mutating routes, providers, or components in one SHALL NOT mutate another context or the app router definition.

#### Scenario: [Contract] Mutating one context leaves the other unchanged

- **WHEN** routes, DI providers, or components are mutated in one of two contexts
- **THEN** the other context and the app router definition SHALL retain their original state

### Requirement: Live-client ContextVar and fallback flag are bound per context [INV-CTX-005]

- **Boundary**: `contract`
- **Scope**: `webcompy/utils/_environment.py` (`_live_client_cv`, `_live_client_fallback`, `_set_live_client_fallback`), bound in `webcompy/app/_render_context.py`

Construction SHALL bind the live-client ContextVar to the context value and, only for live contexts, set the fallback flag; disposal SHALL restore both, walking past disposed contexts, in any disposal order.

#### Scenario: [Contract] Overlapping contexts restore live-client state in any order

- **WHEN** two live-client contexts overlap and are disposed in either order
- **THEN** live-client resolution SHALL remain `True` while either survives and SHALL return to the saved outer value after the last disposal
