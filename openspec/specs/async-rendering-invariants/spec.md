# async-rendering-invariants Specification

## Purpose

Permanent implementation invariants for async rendering in WebComPy: cached DOM node presence is tested by identity at creation, repositioning, adoption, collection, and reconcile-reuse sites, because a present Direct Pyodide wrapper may evaluate falsy. Callback execution ordering needs no invariant extraction: it is fully observable in the DOM and in completion order at signal-setter return, and is pinned by REQ-ASYNCR-010, REQ-ASYNCR-011, and REQ-ASYNCR-018. Private symbols and source paths appear only in Scope lines here.

## Requirements

### Requirement: Cached DOM node presence shall be tested by identity [INV-ASYNCR-001]

- **Boundary**: `contract`
- **Scope**: `elements/types/_abstract.py` (`_get_node`), `elements/types/_dynamic.py` (`_reposition_node`, `_patch_children`, `_collect_owned_nodes`, `_subtree_needs_render`), `elements/types/_repeat.py` (reconcile reuse check)

Scope code SHALL test cached-node presence by `is None` / `is not None` identity, never truthiness, when deciding creation, adoption, collection, needs-render, or repositioning.

#### Scenario: [Contract] Falsy wrapper still counts as cached

- **WHEN** a Scope site reads a cached node whose wrapper evaluates falsy
- **THEN** the site SHALL treat the node as present
- **AND** the site SHALL NOT create a replacement node
