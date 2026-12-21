# Delta Specification: loading-screen

## ADDED Requirements

### Requirement: LoadingController error accessibility, reload action, and completion observer
The TypeScript `LoadingController` SHALL preserve the 5 standard stage messages (`runtime_prepare`, `runtime_download`, `packages`, `runtime_ready`, `app_start`), display errors by updating the substatus message and removing `aria-hidden` from `[data-wc-substatus]` (leaving `#webcompy-loading` `aria-hidden` semantics unchanged), bind `[data-wc-reload]` click events to `window.location.reload()`, and observe `data-wc-complete` via `MutationObserver` to dismiss the loading screen upon completion.

#### Scenario: Error state reveals substatus to assistive technology
- **WHEN** `LoadingController.showError(message)` is invoked after a runtime bootstrap failure
- **THEN** `[data-wc-substatus]` displays the error message and has its `aria-hidden` attribute removed

#### Scenario: User clicks reload control on error screen
- **WHEN** a user clicks `[data-wc-reload]`
- **THEN** `window.location.reload()` is called

#### Scenario: Loading screen dismisses when completion attribute is set
- **WHEN** the application sets `data-wc-complete` on the observed loading element
- **THEN** the `MutationObserver` triggers dismissal and disconnects cleanly
