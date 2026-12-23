# virtual-dom-testing Specification

## Purpose

Verification specification for `virtual-dom`: each requirement traces exactly one `REQ-VDOM-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed server ports and virtual nodes, without a browser or network access.

## Requirements

### Requirement: virtual node creation verification [TEST-VDOM-001]

- **Traces**: `REQ-VDOM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `create_element` uppercase `nodeName`/`nodeType == 1`/marker, `create_text_node` `#text`/`nodeType == 3`/`textContent`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_element("div")` returns `nodeName == "DIV"`, `nodeType == 1`, and `__webcompy_node__ == True`; `create_text_node("hello")` returns `nodeName == "#text"`, `nodeType == 3`, and `textContent == "hello"`.

#### Scenario: Traced requirement 001 holds

- **WHEN** element and text nodes are created through `ServerDOMPort`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: tree operations verification [TEST-VDOM-002]

- **Traces**: `REQ-VDOM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `appendChild`/`insertBefore`/`replaceChild`/`removeChild`/`remove`, reparenting detach from prior parent, missing reference/target `ValueError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: append, insert-before, replace, remove-child, and remove produce the stated `childNodes` order and `parentNode` links; reparenting detaches from the prior parent; a missing reference or target child raises `ValueError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** each tree operation and each reparenting and missing-child case is exercised on constructed virtual trees
- **THEN** every stated pass criterion SHALL hold with exact child order, parent links, and exception type

### Requirement: attributes and listeners verification [TEST-VDOM-003]

- **Traces**: `REQ-VDOM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; attribute set/get/missing-get/remove/has/names, listener add/dispatch/remove-by-identity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: attribute set, get, missing-get, remove, presence, and name list match the stated values; a registered handler runs on dispatch and does not run after removal of that handler identity.

#### Scenario: Traced requirement 003 holds

- **WHEN** attributes are stored and read and a handler is added, dispatched, removed, and dispatched again
- **THEN** every stated pass criterion SHALL hold with exact values and invocation counts

### Requirement: event construction verification [TEST-VDOM-004]

- **Traces**: `REQ-VDOM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default event flags/phase/targets, explicit `bubbles`/`cancelable`, `preventDefault` on cancelable vs non-cancelable, `stopPropagation`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default `bubbles` and `cancelable` are `False`, `defaultPrevented` is `False`, `eventPhase` is `0`, and `target` and `currentTarget` are `None`; explicit flags are retained; `preventDefault()` sets `defaultPrevented` only when cancelable; `stopPropagation()` during dispatch stops ancestor traversal.

#### Scenario: Traced requirement 004 holds

- **WHEN** events are constructed with default and explicit flags and `preventDefault()` and `stopPropagation()` are exercised
- **THEN** every stated pass criterion SHALL hold with exact flag, phase, and target values

### Requirement: event dispatch verification [TEST-VDOM-005]

- **Traces**: `REQ-VDOM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-bubbling target phase `2`, bubbling ancestor phase `3`, `stopPropagation` halt, `preventDefault` return boolean, post-dispatch reset
- **Pass-Criteria**: The traced behavior SHALL hold exactly: non-bubbling dispatch runs at-target handlers (`eventPhase == 2`, `target` and `currentTarget` set); bubbling runs ancestors in order (`eventPhase == 3`); `stopPropagation()` skips remaining ancestors; return is `not defaultPrevented`; after return `eventPhase == 0` and `currentTarget` is `None`.

#### Scenario: Traced requirement 005 holds

- **WHEN** non-bubbling, bubbling, stopped, and prevented events are dispatched on a three-level tree
- **THEN** every stated pass criterion SHALL hold with exact handler order, phases, and return values

### Requirement: HTML serialization verification [TEST-VDOM-006]

- **Traces**: `REQ-VDOM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; nested elements and attributes, void `<br>` tag, escaped text vs raw `script`/`style`, `None` boolean attribute, `innerHTML` override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a nested tree serializes to `<div><h1>Hello</h1></div>`; attributes appear in the opening tag; `<br>` serializes as `<br>`; text under `div` is HTML-escaped; text under `script` or `style` is emitted unescaped; a `None` attribute value emits the bare name; set `innerHTML` replaces children in output.

#### Scenario: Traced requirement 006 holds

- **WHEN** trees covering nesting, attributes, void elements, escaping, raw-text elements, boolean attributes, and `innerHTML` are serialized
- **THEN** every stated pass criterion SHALL hold with exact output strings

### Requirement: plain handler storage verification [TEST-VDOM-007]

- **Traces**: `REQ-VDOM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `ServerFFIPort.create_proxy` identity return, `destroy_proxy` `None` no-op, virtual-node dispatch invocation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `ServerFFIPort.create_proxy(handler)` returns the identical callable, `destroy_proxy(proxy)` returns `None`, and dispatch on a virtual node invokes the original callable.

#### Scenario: Traced requirement 007 holds

- **WHEN** a handler passes through the server FFI port and is then registered and dispatched on a virtual node
- **THEN** every stated pass criterion SHALL hold with exact callable identity and invocation count

### Requirement: server port imports verification [TEST-VDOM-008]

- **Traces**: `REQ-VDOM-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `VirtualDOMNode`/`VirtualDOMEvent`/`ServerDOMPort` imports from `webcompy_server.ports`, `create_element` instance type
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `VirtualDOMNode`, `VirtualDOMEvent`, and `ServerDOMPort` import from `webcompy_server.ports`, and `ServerDOMPort.create_element` returns an instance of the imported `VirtualDOMNode`.

#### Scenario: Traced requirement 008 holds

- **WHEN** the three names are imported from `webcompy_server.ports` and an element is created
- **THEN** every stated pass criterion SHALL hold with exact import success and instance type

### Requirement: comment node creation verification [TEST-VDOM-009]

- **Traces**: `REQ-VDOM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `create_comment` `#comment`/`nodeType == 8`/data, append/insert positioning, `removeChild`/`remove` removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_comment("webcompy-teleport-anchor")` returns `nodeName == "#comment"`, `nodeType == 8`, and `textContent == "webcompy-teleport-anchor"`; the node appears in `childNodes` after append and insert and is removed by `removeChild` and `remove`.

#### Scenario: Traced requirement 009 holds

- **WHEN** a comment node is created and exercised through append, insert, and both removal operations
- **THEN** every stated pass criterion SHALL hold with exact name, type, data, position, and removal

### Requirement: comment serialization verification [TEST-VDOM-010]

- **Traces**: `REQ-VDOM-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; valid `<!--data-->` delimiter isolation, `--` interior rejection, trailing `-` rejection with zero partial output
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a comment node serializes as `<!--webcompy-teleport-anchor-->` at its position with no data outside the delimiters; data containing `--` or ending in `-` raises `ValueError` with no partial markup emitted.

#### Scenario: Traced requirement 010 holds

- **WHEN** valid and unsafe comment nodes are serialized inside a constructed tree
- **THEN** every stated pass criterion SHALL hold with exact output strings and exception type

### Requirement: comment text exclusion verification [TEST-VDOM-011]

- **Traces**: `REQ-VDOM-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; mixed text-and-comment element aggregation, comment-only empty string, comment node own `textContent`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an element containing text nodes and a comment node returns only the concatenated text-node content from `textContent`; a comment-only element returns `""`; the comment node returns its own data.

#### Scenario: Traced requirement 011 holds

- **WHEN** `textContent` is read on mixed-content, comment-only, and comment nodes
- **THEN** every stated pass criterion SHALL hold with exact string equality

### Requirement: selector resolution verification [TEST-VDOM-012]

- **Traces**: `REQ-VDOM-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; ID/descendant/child combinators, unsupported syntax `ValueError`, tag/class case sensitivity, unattached/`get_element_by_id` `None`, comment boundary skip
- **Pass-Criteria**: The traced behavior SHALL hold exactly: ID, descendant, and child selectors return the first depth-first match, tree unchanged; unsupported syntax raises `ValueError` even unattached; class is case-sensitive, type is ASCII case-insensitive; unattached returns `None`; comments never match or block siblings; `get_element_by_id` returns `None`.

#### Scenario: Traced requirement 012 holds

- **WHEN** selectors for ID, descendant, child, unsupported, case, unattached, and comment cases run on attached and unattached documents
- **THEN** every stated pass criterion SHALL hold with exact node identity, `None` results, and exception type

### Requirement: lazy static markup verification [TEST-VDOM-013]

- **Traces**: `REQ-VDOM-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy serialization with zero child nodes and `innerHTML == None`, first access one-time materialization preserving subclass, repeated access reuse
- **Pass-Criteria**: The traced behavior SHALL hold exactly: serialization emits root attributes and exact inner markup, `innerHTML` stays `None`, and zero child nodes are constructed; first child, text, query, or mutation access materializes same-class children once with attributes, text, decoded entities, and parent links; repeated access reuses identical children.

#### Scenario: Traced requirement 013 holds

- **WHEN** a static-subtree node is serialized, accessed, and mutated on plain and subclass instances
- **THEN** every stated pass criterion SHALL hold with exact output, construction counts, child identity, and node classes
