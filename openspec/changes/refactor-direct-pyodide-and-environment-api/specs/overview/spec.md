# Delta Specification: overview

## MODIFIED Requirements

### Requirement: WebComPy shall enable building web applications entirely in Python
Developers SHALL be able to define signal state, compose UIs, handle user events, and manage navigation entirely in Python, without writing JavaScript. The application SHALL run in the browser directly on Pyodide (bootstrapped by WebComPy's minimal TypeScript host runtime) at runtime, and SHALL produce deployable static sites for production.

#### Scenario: Building a signal counter component
- **WHEN** a developer creates a component with a `Signal(0)` counter and increments it on a button click
- **THEN** the displayed count SHALL update automatically without manual DOM manipulation
- **AND** the application runs in the browser directly on Pyodide without a server at runtime
