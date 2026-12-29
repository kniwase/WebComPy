# flow-ui-invariants Specification

## Purpose

Permanent architectural invariants governing `webcompy.flow`: strict two-layer delegation to `webcompy.ui` with zero custom DOM or CSS widget ownership, and preservation of the four-package workspace topology without a separate meta-framework.

## ADDED Requirements

### Requirement: webcompy.flow SHALL own zero custom DOM widgets or stylesheets [INV-FLOW-001]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/flow/`

Every visual widget exposed on `FlowUI` MUST delegate to a public three-namespace `webcompy.ui` component or core `webcompy.elements` structural/control-flow primitive (`div`, `switch`/`SwitchElement`, `repeat`/`RepeatElement`). The `webcompy.flow` submodule SHALL contain zero `.css` files and SHALL NOT define private custom elements or bespoke styled DOM widgets.

#### Scenario: [Contract] Flow package contains zero stylesheets or bespoke custom elements

- **WHEN** static inspection scans the `webcompy.flow` submodule
- **THEN** zero `.css` files and zero private custom-element widget definitions SHALL exist outside `webcompy.ui`

### Requirement: webcompy.flow SHALL live inside core webcompy without adding a fifth package or meta-framework [INV-FLOW-002]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py`, `packages/webcompy/src/webcompy/flow/`, `pyproject.toml`

`webcompy.flow` MUST reside inside the core `webcompy` distribution as a PEP 562 lazy submodule preserving `INV-PKGTOP-001`. It SHALL NOT introduce a fifth workspace package or a meta-framework app/router wrapper replacing `WebComPyApp`, `Router`, or `SubRouter`.

#### Scenario: [Contract] Workspace retains four distributions and core Router owns routing

- **WHEN** workspace package manifests and `webcompy.flow` exports are inspected
- **THEN** exactly four workspace distributions SHALL exist and `webcompy.flow` SHALL export no replacement app or router class
