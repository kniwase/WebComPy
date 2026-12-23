# Spec Delta

## ADDED Requirements

### Requirement: VirtualDOMNode shall satisfy the DOMNode Protocol [REQ-VDOM-001]

- **Boundary**: `contract`

`VirtualDOMNode` SHALL satisfy the `DOMNode` Protocol using Python data structures with no browser API access. `ServerDOMPort.create_element(tag)` SHALL return an element node and `create_text_node(text)` SHALL return a text node.

#### Scenario: [Contract] Creating a virtual element node

- **WHEN** `ServerDOMPort.create_element("div")` is called
- **THEN** a `VirtualDOMNode` with `nodeName == "DIV"` SHALL be returned
- **AND** `nodeType == 1` and `__webcompy_node__` SHALL be `True`

#### Scenario: [Contract] Creating a virtual text node

- **WHEN** `ServerDOMPort.create_text_node("hello")` is called
- **THEN** a `VirtualDOMNode` with `nodeName == "#text"` SHALL be returned
- **AND** `textContent == "hello"` and `nodeType == 3`

### Requirement: VirtualDOMNode tree operations shall match DOM semantics [REQ-VDOM-002]

- **Boundary**: `contract`

`appendChild`, `insertBefore`, `replaceChild`, and `removeChild` SHALL maintain `childNodes` order and parent links; inserting a node with a parent SHALL detach it from that parent first. A missing reference or target child SHALL raise `ValueError`. `remove()` SHALL detach the node from its parent.

#### Scenario: [Contract] Building a virtual tree

- **WHEN** `parent.appendChild(child1)` and `parent.appendChild(child2)` are called on a `VirtualDOMNode`
- **THEN** `parent.childNodes` SHALL contain `[child1, child2]` in order
- **AND** `child1.parentNode` and `child2.parentNode` SHALL be `parent`

#### Scenario: [Contract] Inserting before a reference node

- **WHEN** `parent.insertBefore(child3, child2)` is called
- **THEN** `parent.childNodes` SHALL contain `[child1, child3, child2]` in order

#### Scenario: [Contract] Replacing a child node

- **WHEN** `parent.replaceChild(new_child, child1)` is called
- **THEN** `new_child` SHALL occupy `child1` position in `parent.childNodes`
- **AND** `parent.childNodes` SHALL no longer contain `child1`

#### Scenario: [Contract] Removing a child from the virtual tree

- **WHEN** `parent.removeChild(child1)` is called
- **THEN** `parent.childNodes` SHALL no longer contain `child1`

#### Scenario: [Contract] Removing a node from its parent

- **WHEN** `child.remove()` is called
- **THEN** `child` SHALL be removed from its parent `childNodes`

### Requirement: VirtualDOMNode shall store attributes and events [REQ-VDOM-003]

- **Boundary**: `contract`

`setAttribute(name, value)` SHALL store the value, `getAttribute(name)` SHALL return it or `None`, `removeAttribute(name)` SHALL delete it, `hasAttribute(name)` SHALL report presence, and `getAttributeNames()` SHALL list stored names. `addEventListener` SHALL record a handler and `removeEventListener` SHALL remove that handler identity.

#### Scenario: [Contract] Setting and reading attributes on a virtual node

- **WHEN** `node.setAttribute("id", "my-id")` is called
- **THEN** `node.getAttribute("id")` SHALL return `"my-id"`
- **AND** `node.hasAttribute("id")` SHALL return `True`
- **AND** `node.getAttributeNames()` SHALL include `"id"`

#### Scenario: [Contract] Registering event listeners on a virtual node

- **WHEN** `node.addEventListener("click", handler)` is called and a matching event is dispatched
- **THEN** the handler SHALL be invoked with the event
- **WHEN** `node.removeEventListener("click", handler)` is called and the event is dispatched again
- **THEN** the handler SHALL NOT be invoked again

### Requirement: VirtualDOMEvent shall satisfy the DOMEvent Protocol [REQ-VDOM-004]

- **Boundary**: `contract`

`VirtualDOMEvent` SHALL satisfy the `DOMEvent` Protocol with `type`, `bubbles`, `cancelable`, `target`, `currentTarget`, `defaultPrevented`, `eventPhase`, and `timeStamp`. `ServerDOMPort.create_event(type)` and direct construction SHALL use `bubbles=False` and `cancelable=False` by default.

#### Scenario: [Contract] Constructing a VirtualDOMEvent

- **WHEN** `VirtualDOMEvent("click")` is created
- **THEN** `event.type` SHALL be `"click"` with `bubbles == False` and `cancelable == False`
- **AND** `defaultPrevented == False`, `eventPhase == 0`, and `target` and `currentTarget` SHALL be `None`

#### Scenario: [Contract] Constructing a bubbling cancelable event

- **WHEN** `VirtualDOMEvent("submit", bubbles=True, cancelable=True)` is created
- **THEN** `event.bubbles` SHALL be `True` and `event.cancelable` SHALL be `True`

#### Scenario: [Contract] preventDefault on a cancelable event

- **WHEN** `event = VirtualDOMEvent("click", cancelable=True)` and `event.preventDefault()` is called
- **THEN** `event.defaultPrevented` SHALL be `True`

#### Scenario: [Contract] preventDefault on a non-cancelable event is ignored

- **WHEN** `event = VirtualDOMEvent("click", cancelable=False)` and `event.preventDefault()` is called
- **THEN** `event.defaultPrevented` SHALL remain `False`

#### Scenario: [Contract] stopPropagation

- **WHEN** `event.stopPropagation()` is called during `dispatchEvent` handler execution
- **THEN** further ancestor traversal SHALL be stopped

### Requirement: VirtualDOMNode.dispatchEvent() shall implement standard event propagation [REQ-VDOM-005]

- **Boundary**: `contract`

`dispatchEvent(event)` SHALL invoke `event.type` handlers at the target (`eventPhase == 2`), then bubble to ancestors (`eventPhase == 3`) when `event.bubbles` is `True`. No capture phase SHALL run. Dispatch SHALL set `target`, update `currentTarget`, honor `stopPropagation()`, reset `eventPhase` to `0` and `currentTarget` to `None`, and return `not event.defaultPrevented`.

#### Scenario: [Contract] Dispatching a non-bubbling event on the target

- **WHEN** `node.addEventListener("click", handler)` is called, `VirtualDOMEvent("click", bubbles=False)` is created, and `node.dispatchEvent(event)` is called
- **THEN** during the handler `event.target` and `event.currentTarget` SHALL be `node` and `eventPhase` SHALL be `2`
- **AND** the handler SHALL be invoked with `event`, no ancestor handler SHALL run, and after return `eventPhase == 0` and `currentTarget` SHALL be `None`

#### Scenario: [Contract] Dispatching a bubbling event through ancestors

- **WHEN** `grandchild` is a child of `child` and `child` is a child of `parent`, handlers are registered on all three, a bubbling `click` event is created, and `grandchild.dispatchEvent(event)` is called
- **THEN** the `grandchild`, `child`, then `parent` handlers SHALL run in that order
- **AND** during bubbling `currentTarget` SHALL be `child`, then `parent`

#### Scenario: [Contract] stopPropagation during bubbling

- **WHEN** `child.addEventListener("click", lambda e: e.stopPropagation())` is registered and `grandchild.dispatchEvent(VirtualDOMEvent("click", bubbles=True))` is called
- **THEN** `parent_handler` SHALL NOT be invoked

#### Scenario: [Contract] dispatchEvent returns bool indicating default prevented

- **WHEN** a handler calls `event.preventDefault()` on a cancelable event during dispatch
- **THEN** `node.dispatchEvent(event)` SHALL return `False`
- **WHEN** no handler calls `preventDefault()`
- **THEN** `node.dispatchEvent(event)` SHALL return `True`

### Requirement: ServerDOMPort.render_html() shall serialize VirtualDOMNode trees to HTML [REQ-VDOM-006]

- **Boundary**: `contract`

`ServerDOMPort.render_html(node)` SHALL serialize the tree to HTML, escaping attribute values and text, except text whose parent is `script` or `style` SHALL be emitted unescaped. Void elements SHALL emit only an opening tag. A `None` attribute value SHALL emit the bare attribute name. A node with `innerHTML` set SHALL emit that value instead of its children.

#### Scenario: [Contract] Serializing a simple element tree

- **WHEN** `ServerDOMPort.render_html(root)` is called on a tree with `div > h1("Hello")`
- **THEN** the output SHALL be `<div><h1>Hello</h1></div>`

#### Scenario: [Contract] Serializing elements with attributes

- **WHEN** `ServerDOMPort.render_html(root)` is called on a virtual `<a href="https://example.com">Click</a>` tree
- **THEN** the output SHALL include `href="https://example.com"` in the opening tag

#### Scenario: [Contract] Serializing void elements

- **WHEN** `ServerDOMPort.render_html(root)` is called on a virtual `<br>` element
- **THEN** the output SHALL be `<br>`

#### Scenario: [Contract] HTML-escaping text content

- **WHEN** a text node under a `div` contains `<script>alert("xss")</script>`
- **THEN** `render_html()` SHALL escape `<`, `>`, `&`, and `"` so the output SHALL NOT contain an unescaped `<script>` tag
- **WHEN** a text node under a `script` element contains `<` or `&`
- **THEN** that text SHALL be emitted unescaped

### Requirement: VirtualDOMNode shall not require FFI proxy wrapping [REQ-VDOM-007]

- **Boundary**: `contract`

Event handlers on `VirtualDOMNode` SHALL be plain Python callables stored without wrapping. `ServerFFIPort.create_proxy(handler)` SHALL return `handler` unchanged and `ServerFFIPort.destroy_proxy(proxy)` SHALL do nothing.

#### Scenario: [Contract] Event handler on server-side node uses plain callable

- **WHEN** `node.addEventListener("click", my_handler)` is called on a `VirtualDOMNode` and a `click` event is dispatched
- **THEN** `my_handler` SHALL be invoked as the original callable

### Requirement: VirtualDOMNode and VirtualDOMEvent shall be importable from webcompy_server.ports [REQ-VDOM-008]

- **Boundary**: `contract`

`VirtualDOMNode`, `VirtualDOMEvent`, and `ServerDOMPort` SHALL be importable from `webcompy_server.ports`, and SHALL be the classes used by the server DOM port.

#### Scenario: [Contract] Importing VirtualDOMNode from new path

- **WHEN** code writes `from webcompy_server.ports import VirtualDOMNode, VirtualDOMEvent`
- **THEN** the import SHALL succeed

#### Scenario: [Contract] Importing ServerDOMPort from new path

- **WHEN** code writes `from webcompy_server.ports import ServerDOMPort`
- **THEN** the import SHALL succeed
- **AND** `create_element` on it SHALL return a `VirtualDOMNode`

### Requirement: VirtualDOMNode shall support comment nodes [REQ-VDOM-009]

- **Boundary**: `contract`

`ServerDOMPort.create_comment(data)` SHALL return a `VirtualDOMNode` with `nodeName == "#comment"`, `nodeType == 8`, and `textContent == data`. Comment nodes SHALL participate in `appendChild`, `insertBefore`, `replaceChild`, `removeChild`, `remove`, and `childNodes` as child nodes.

#### Scenario: [Contract] Creating a virtual comment node

- **WHEN** `ServerDOMPort.create_comment("webcompy-teleport-anchor")` is called
- **THEN** a `VirtualDOMNode` with `nodeName == "#comment"` SHALL be returned
- **AND** `nodeType == 8` and `textContent == "webcompy-teleport-anchor"`

#### Scenario: [Contract] Comment nodes participate in tree operations

- **WHEN** a virtual comment node is appended or inserted into a virtual tree
- **THEN** it SHALL appear in `parent.childNodes` at the expected position
- **AND** `remove()` and `removeChild()` SHALL remove it as any other child node

### Requirement: ServerDOMPort.render_html() shall serialize comment nodes [REQ-VDOM-010]

- **Boundary**: `contract`

`ServerDOMPort.render_html()` SHALL serialize a comment node as `<!--data-->` at its position, emitting `data` only inside the delimiters and not escaped as text. Data containing `--` or ending in `-` SHALL raise `ValueError` and emit no partial markup.

#### Scenario: [Contract] Serializing a comment node

- **WHEN** `ServerDOMPort.render_html(root)` is called on a tree containing a comment node with data `webcompy-teleport-anchor`
- **THEN** the output SHALL contain `<!--webcompy-teleport-anchor-->` at the node position

#### Scenario: [Contract] Comment data is not rendered text

- **WHEN** `ServerDOMPort.render_html(root)` is called on a tree containing a comment node
- **THEN** no character of the comment data SHALL appear outside the `<!--` and `-->` delimiters

#### Scenario: [Contract] Unsafe comment data is rejected at serialization

- **WHEN** `ServerDOMPort.render_html(root)` is called on a tree containing a comment node whose data contains `--` or ends with `-`
- **THEN** a `ValueError` SHALL be raised
- **AND** no partial comment markup SHALL be emitted

### Requirement: Comment data shall not contribute to element text aggregation [REQ-VDOM-011]

- **Boundary**: `contract`

For an element node, `textContent` SHALL concatenate descendant text-node content in tree order, excluding comment data at every level. A comment node's own `textContent` SHALL return its data.

#### Scenario: [Contract] Comment children are invisible to element text content

- **WHEN** a virtual element contains text nodes and a comment node with data `webcompy-teleport-anchor`
- **THEN** the element `textContent` SHALL equal the concatenated text-node content only
- **AND** the comment data SHALL NOT appear in the element `textContent`

#### Scenario: [Contract] Comment node keeps its own text content

- **WHEN** `textContent` is read on a virtual comment node
- **THEN** it SHALL return the comment data

### Requirement: ServerDOMPort shall resolve a documented CSS selector subset against the completed document tree [REQ-VDOM-012]

- **Boundary**: `contract`

`query_selector(selector)` SHALL return the first match in the attached tree, or `None` if unmatched or unattached. Supported: type, `.class`, `#id`, compounds, descendant/`>` combinators, comma groups. Unsupported syntax SHALL raise `ValueError` even when unattached. Type matching is ASCII case-insensitive; class/ID matching is case-sensitive.

#### Scenario: [Contract] Id selector resolves against completed scaffold

- **WHEN** the assembled virtual document contains `<div id="footer-root">` outside the app subtree and `query_selector("#footer-root")` is called after assembly completes
- **THEN** the returned node SHALL be that `div`
- **AND** the node graph SHALL be unchanged by the query

#### Scenario: [Contract] Descendant combinator matches in document order

- **WHEN** the document contains two elements matching `.menu-host`, one nested inside the other
- **THEN** `query_selector(".wrapper .menu-host")` SHALL return the node first in depth-first document order among matches

#### Scenario: [Contract] Child combinator restricts direct parentage

- **WHEN** an element `.a` has a direct child `.b` and a deeper descendant `.b`
- **THEN** `query_selector(".a > .b")` SHALL return the first node whose parent satisfies the direct child relation

#### Scenario: [Contract] Unsupported syntax raises ValueError

- **WHEN** `query_selector("input[type=text]")` is called
- **THEN** a `ValueError` SHALL be raised
- **AND** no partial match SHALL be returned

#### Scenario: [Contract] Class matching is case-sensitive while tag matching is not

- **WHEN** the document contains `<span class="Foo">` and `query_selector(".Foo")` is called
- **THEN** the returned node SHALL be that `span`
- **WHEN** `query_selector(".foo")` is called against the same document
- **THEN** `None` SHALL be returned
- **WHEN** `query_selector("SECTION.Foo")` is called against a document containing `<section class="Foo">`
- **THEN** the `section` SHALL match

#### Scenario: [Contract] No attached document returns None

- **WHEN** `query_selector("body")` is called on a standalone `ServerDOMPort` with no assembled document
- **THEN** `None` SHALL be returned
- **AND** `get_element_by_id("body")` SHALL return `None`

#### Scenario: [Contract] Comment nodes participate as boundary siblings only

- **WHEN** a query resolves over a subtree containing comment nodes between element children
- **THEN** comments SHALL never be returned as matches
- **AND** they SHALL NOT prevent matching of adjacent element children

### Requirement: ServerDOMPort and VirtualDOMNode shall serialize static inner HTML lazily without interfering with RawHTMLElement [REQ-VDOM-013]

- **Boundary**: `contract`

A static-subtree node SHALL carry deferred inner markup distinct from `innerHTML` and SHALL serialize by emitting that markup without creating child nodes. Reading `childNodes` or `textContent`, querying, or mutating children SHALL materialize the markup once into child nodes of the same class as the parent, with attributes, text, and decoded entities intact, before the operation completes.

#### Scenario: [Contract] SSR and static generation emit lazy static inner HTML without child node allocation

- **WHEN** a static-subtree element with inner markup `<code class="language-python">x</code>` is serialized by `ServerDOMPort.render_html()`
- **THEN** the emitted HTML SHALL include the root attributes and exact inner markup with no child node instances created
- **AND** `node.innerHTML` SHALL remain `None`

#### Scenario: [Contract] Reading childNodes or running CSS queries triggers one-time lazy materialization preserving node class

- **WHEN** `childNodes`, `textContent`, or a selector query accesses a static-subtree node, including a `FakeDOMNode` subclass instance
- **THEN** the deferred markup SHALL be parsed once into child instances of the same class as the node, with parent links, attributes, text nodes, and decoded entities intact
- **AND** repeated access SHALL NOT re-parse: child identities and counts SHALL stay unchanged

## REMOVED Requirements

### Requirement: VirtualDOMNode shall satisfy the DOMNode Protocol
**Reason**: Refreshed with a REQ-VDOM identifier and public protocol terms.
**Migration**: Replaced by REQ-VDOM-001 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode tree operations shall match DOM semantics
**Reason**: Refreshed with a REQ-VDOM identifier, reparenting, and error cases.
**Migration**: Replaced by REQ-VDOM-002 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode shall store attributes and events
**Reason**: Refreshed with a REQ-VDOM identifier and observable listener behavior.
**Migration**: Replaced by REQ-VDOM-003 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMEvent shall satisfy the DOMEvent Protocol
**Reason**: Refreshed with a REQ-VDOM identifier and compact default state.
**Migration**: Replaced by REQ-VDOM-004 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode.dispatchEvent() shall implement standard event propagation
**Reason**: Refreshed with a REQ-VDOM identifier, post-dispatch reset, and a registered at-target handler case.
**Migration**: Replaced by REQ-VDOM-005 in the ADDED Requirements of this delta.

### Requirement: ServerDOMPort.render_html() shall serialize VirtualDOMNode trees to HTML
**Reason**: Refreshed with a REQ-VDOM identifier and the raw-text element exception.
**Migration**: Replaced by REQ-VDOM-006 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode shall not require FFI proxy wrapping
**Reason**: Refreshed with a REQ-VDOM identifier and observable handler invocation.
**Migration**: Replaced by REQ-VDOM-007 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode and VirtualDOMEvent shall be importable from webcompy_server.ports
**Reason**: Refreshed with a REQ-VDOM identifier and public import paths only.
**Migration**: Replaced by REQ-VDOM-008 in the ADDED Requirements of this delta.

### Requirement: VirtualDOMNode shall support comment nodes
**Reason**: Refreshed with a REQ-VDOM identifier.
**Migration**: Replaced by REQ-VDOM-009 in the ADDED Requirements of this delta.

### Requirement: ServerDOMPort.render_html() shall serialize comment nodes
**Reason**: Refreshed with a REQ-VDOM identifier.
**Migration**: Replaced by REQ-VDOM-010 in the ADDED Requirements of this delta.

### Requirement: Comment data shall not contribute to element text aggregation
**Reason**: Refreshed with a REQ-VDOM identifier and every-level exclusion.
**Migration**: Replaced by REQ-VDOM-011 in the ADDED Requirements of this delta.

### Requirement: ServerDOMPort shall resolve a documented CSS selector subset against the completed document tree
**Reason**: Refreshed with a REQ-VDOM identifier and parse-before-unattached behavior.
**Migration**: Replaced by REQ-VDOM-012 in the ADDED Requirements of this delta.

### Requirement: ServerDOMPort and VirtualDOMNode shall serialize static inner HTML lazily without interfering with RawHTMLElement
**Reason**: Refreshed with a REQ-VDOM identifier and public observable deferral terms.
**Migration**: Replaced by REQ-VDOM-013 in the ADDED Requirements of this delta.
