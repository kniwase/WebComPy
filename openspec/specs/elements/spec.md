# Elements (Virtual DOM)

## Purpose

The element system is how WebComPy represents and manipulates the user interface. Rather than requiring developers to write HTML templates or JSX, WebComPy provides a Python API for constructing element trees — each element corresponds to a DOM node, and signal values can be used directly as attributes, text content, or list sources.

The system does not use virtual DOM diffing. Instead, it takes a direct approach: when a reactive value changes, the specific DOM node that depends on that value is updated in place. For dynamic content (conditional rendering and list rendering), the entire subtree is regenerated when the controlling value changes. This trades fine-grained efficiency for implementation simplicity.

**What WebComPy does not yet provide:** WebComPy's `repeat` now supports key-based reconciliation and dict-based rendering for efficient DOM updates. Conditional branches (`switch`) reuse DOM nodes when branches share structure via patching, but complete subtree replacement still occurs when branch structures differ entirely.

`Suspense` is a `DynamicElement` (like `SwitchElement` and `RepeatElement`) that provides a declarative async boundary. It shows fallback content while children are loading and swaps to real content on completion. See the `suspense` spec for details.

## Requirements


### Requirement: Rendering shall use a single unified code path in both environments [REQ-ELEM-001]

- **Boundary**: `contract`

Every element type SHALL render through one shared path in both environments: the active DOM port creates the element node, and attributes, children, and handlers are applied through the common DOM node interface. A static-subtree element MAY use the port bulk-creation hook and SHALL fall back to per-child creation when the hook is absent.

#### Scenario: [Contract] Rendering a div in the browser

- **WHEN** an element renders in the browser
- **THEN** the browser port element-creation operation SHALL be called for the tag
- **AND** the returned node SHALL wrap a real DOM element with attributes and handlers applied

#### Scenario: [Contract] Rendering a div on the server

- **WHEN** an element renders on the server
- **THEN** the server port element-creation operation SHALL be called for the tag
- **AND** the returned virtual node SHALL have the uppercase tag name, attributes and handlers applied, and no exception

#### Scenario: [Contract] Static-subtree element falls back when the port hook is absent

- **WHEN** a static-subtree element renders against a port whose bulk hook returns nothing
- **THEN** descendant elements SHALL materialize and render through standard per-child creation
- **AND** the resulting DOM tree SHALL match the bulk-created structure

### Requirement: AppDocumentRoot shall work in both environments [REQ-ELEM-002]

- **Boundary**: `contract`

The app mount root SHALL obtain its DOM node in both environments: in the browser it SHALL query the existing mount element for hydration; on the server it SHALL create a virtual node carrying the mount tag and `id`. Neither path SHALL raise.

#### Scenario: [Contract] Server-side mount root creates a virtual mount node

- **WHEN** the mount root initializes on the server
- **THEN** a virtual node SHALL be returned with the mount tag name and an `id` matching the selector
- **AND** the node SHALL be marked framework-managed with no exception

#### Scenario: [Contract] Browser-side mount root queries existing DOM

- **WHEN** the mount root initializes in the browser with prerendered markup
- **THEN** the existing mount element SHALL be located by selector for hydration
- **AND** prerendered attributes SHALL be cleaned up and hydration SHALL proceed

### Requirement: Signal values in elements shall update the DOM automatically [REQ-ELEM-003]

- **Boundary**: `end-user`

A reactive value used as an element attribute or text content SHALL update its DOM node automatically when the value changes, with no developer intervention.

#### Scenario: [EndUser] Using a signal attribute

- **WHEN** a developer writes `input_(value=my_reactive_text)` (or `raw.INPUT({"value": my_reactive_text})`)
- **AND** later sets `my_reactive_text.value = "new text"`
- **THEN** the input element `value` attribute SHALL update in the DOM

#### Scenario: [EndUser] Using signal text content

- **WHEN** a developer writes text content from a reactive count
- **AND** later increments the count
- **THEN** the text content in the DOM SHALL update to the new count

### Requirement: Child node type alias shall accept all renderable node types [REQ-ELEM-004]

- **Boundary**: `api`

`ElementChildren` SHALL be the single child type alias accepting an element, a reactive text value, a string, or `None`, covering every element subclass including dynamic containers without per-type listing.

#### Scenario: [API] switch() result is a valid child node

- **WHEN** a node generator returns a `switch` result
- **THEN** the return value SHALL be valid as `ElementChildren` under static type checking

#### Scenario: [API] repeat() and multi-line results are valid child nodes

- **WHEN** a node generator returns a `repeat` result or a multi-line text result
- **THEN** the return value SHALL be valid as `ElementChildren` under static type checking

#### Scenario: [API] Future dynamic element types are automatically covered

- **WHEN** a new dynamic element subclass is introduced
- **THEN** its instances SHALL be valid as `ElementChildren` without editing the alias

### Requirement: Conditional rendering shall display one branch at a time [REQ-ELEM-005]

- **Boundary**: `end-user`

`switch` SHALL render the first matching branch template only; changing conditions SHALL remove the previous branch and render the new one. A branch MAY be a dynamic element rendered transparently in the parent node, and new-component after-rendering hooks SHALL run after DOM updates complete.

#### Scenario: [EndUser] Switching between display modes

- **WHEN** `is_admin` becomes true in a two-branch switch with a default
- **THEN** the admin panel SHALL be rendered
- **WHEN** `is_admin` becomes false and `is_user` becomes true
- **THEN** the admin panel SHALL be removed and the user panel SHALL be rendered

#### Scenario: [EndUser] Switching routes runs after-rendering hooks after mount

- **WHEN** the route changes through a switch-based router view
- **AND** the new page has an after-rendering hook starting async work
- **THEN** the new component SHALL be fully mounted before the hook runs
- **AND** the async work SHALL run outside the signal-callback chain that triggered the switch

#### Scenario: [EndUser] Switch branch containing a repeat element

- **WHEN** the list-view branch containing a repeat becomes active
- **THEN** the repeat items SHALL render inside the switch parent DOM node
- **WHEN** the branch becomes inactive
- **THEN** the repeat and all its items SHALL be removed

### Requirement: List and dict rendering shall map signal collections to element templates with type-safe overloads [REQ-ELEM-006]

- **Boundary**: `api`

`repeat` SHALL provide three static `@overload` signatures matching runtime arity: dict value+key, unkeyed list single-arg, and custom-key list value+key. Unkeyed lists invoke 1-arg `(value)` templates (rebuilding fully); keyed lists and dicts invoke 2-arg `(value, key)` templates (reusing persisting keys), raising `TypeError` on mismatched runtime arity.

#### Scenario: [API] Rendering a list of items with a key function

- **WHEN** `repeat` renders items with a custom key function and `items.append(new_item)` is called
- **THEN** one item element SHALL exist per item and only the new item element SHALL be created and appended
- **AND** existing item elements SHALL remain in the DOM unchanged

#### Scenario: [API] Rendering a list without keys rebuilds fully

- **WHEN** `repeat` renders a list with a single-argument template and no key, and `items.append(new_item)` is called
- **THEN** the entire list SHALL be regenerated with the new item included

#### Scenario: [API] Rendering a ReactiveDict with a value-only template

- **WHEN** a caller checks a 1-arg value-only lambda with `repeat` on a dict or executes it dynamically
- **THEN** static type checking SHALL reject the 1-arg dict overload and runtime invocation SHALL pass `(value, key)` and raise `TypeError`

#### Scenario: [API] Rendering a ReactiveDict with a value-key template

- **WHEN** `repeat` renders a dict with a value+key template
- **THEN** one element SHALL be rendered per key-value pair, keyed by dict keys for reuse

### Requirement: Dynamic containers shall assign child node indices by cumulative node offset [REQ-ELEM-007]

- **Boundary**: `contract`

Dynamic containers SHALL assign each child a position equal to the container position plus the total node counts of preceding siblings, on render, refresh, reconciliation, and hydration. Enumerate position SHALL NOT be used; single-node children coincide under both schemes.

#### Scenario: [Contract] Multi-line for-loop renders all items initially and after mutation

- **WHEN** a multi-line reactive loop body renders over a list
- **THEN** the initial DOM SHALL contain one element per item in order with no loss or overlap
- **WHEN** the first item is removed from the list
- **THEN** the refreshed DOM SHALL contain exactly the updated items in order

#### Scenario: [Contract] Multi-element if branch toggles without losing nodes

- **WHEN** a multi-element branch toggles off and on
- **THEN** the outgoing nodes SHALL be removed and all incoming elements SHALL be present at correct positions

#### Scenario: [Contract] Keyed reconciliation positions fragment children without overlap

- **WHEN** keyed or dict repeat templates produce multi-node children and the collection mutates
- **THEN** reused and new children SHALL be positioned by cumulative offset with no overlapping positions

#### Scenario: [Contract] Reactive if inside a reactive for-loop survives repeated toggles

- **WHEN** a reactive if inside a reactive loop toggles more than once while items mutate
- **THEN** every toggle SHALL update the DOM without error or item loss, in order

#### Scenario: [Contract] Refresh preserves following siblings of a dynamic container

- **WHEN** a dynamic container with a following sibling refreshes after a mutation
- **THEN** the following sibling SHALL remain at its correct position and no sibling node SHALL be removed or replaced

#### Scenario: [Contract] Refresh cancels stale hydration tasks of replaced children

- **WHEN** refresh replaces children whose hydration render tasks are pending
- **THEN** no pending task for a replaced child SHALL execute and no duplicated nodes SHALL appear
- **AND** tasks for keyed children reused by reconciliation SHALL still run to completion

### Requirement: Index assignment base SHALL match the container's node ownership [REQ-ELEM-008]

- **Boundary**: `contract`

Regular containers SHALL index children from their own node; dynamic containers without their own DOM node SHALL index from the container position within the nearest DOM ancestor. The rule SHALL hold on render, refresh, reconciliation, and hydration.

#### Scenario: [Contract] Non-zero-offset regular element preserves trailing siblings

- **WHEN** a regular element at a non-zero position contains a dynamic child followed by static siblings, and the iterable mutates
- **THEN** the static siblings SHALL remain in their original order after the dynamic nodes

#### Scenario: [Contract] Dynamic container at non-zero offset positions children in its parent

- **WHEN** a dynamic container at position `k > 0` re-renders its children
- **THEN** each child SHALL sit at `k` plus the cumulative offset of preceding siblings inside the nearest DOM ancestor

### Requirement: Child re-indexing shall be consistent with the container kind [REQ-ELEM-009]

- **Boundary**: `contract`

Re-indexing SHALL use base `0` for regular containers and the container position for dynamic containers. A dynamic parent at a non-zero offset SHALL NOT have its children reset to base `0` by any refresh or reparenting path.

#### Scenario: [Contract] RouterView-style dynamic parent preserves preceding siblings

- **WHEN** a dynamic parent at a non-zero offset contains a switch and the condition toggles repeatedly
- **THEN** preceding sibling nodes SHALL remain present and in order after each toggle, with branch content after them

#### Scenario: [Contract] Re-indexing a dynamic parent at offset 0 is unchanged

- **WHEN** a dynamic container sits at position `0` and is re-indexed after refresh or reparenting
- **THEN** assigned positions SHALL equal the values produced under base `0`

### Requirement: Child re-indexing shall eagerly propagate a changed base index into inline Teleports [REQ-ELEM-010]

- **Boundary**: `contract`

A non-recursive re-indexing pass SHALL, in the same pass, re-index an inline-fallback Teleport child one level when its base changed, before the next sibling. Other dynamic children SHALL keep lazy re-indexing on their own paths; a recursive pass SHALL retain full-depth behavior.

#### Scenario: [Contract] Inline Teleport subtree re-indexes after preceding sibling growth

- **WHEN** a pass changes an inline Teleport base and its subtree contains a repeat
- **THEN** the repeat children SHALL receive positions aligned with the new Teleport position in the same pass
- **AND** no drift, re-indexing error, or unbounded recursion SHALL occur

#### Scenario: [Contract] Non-teleport dynamic siblings keep lazy re-indexing

- **WHEN** a non-recursive pass changes the base of a repeat, switch, suspense, or fragment child without an inline Teleport
- **THEN** the pass SHALL NOT descend into that subtree; the child path SHALL re-index it

### Requirement: DynamicElement synchronous refresh shall use a shared helper [REQ-ELEM-011]

- **Boundary**: `contract`

Switch, repeat, and other dynamic elements SHALL share one synchronous-refresh helper encapsulating the event-loop bridging logic instead of duplicating it per subclass. Observable refresh behavior SHALL be identical for every subclass.

#### Scenario: [Contract] Switch and repeat use the shared helper

- **WHEN** a switch or repeat refreshes synchronously
- **THEN** the shared helper SHALL drive its refresh with behavior identical to per-subclass bridging

#### Scenario: [Contract] New dynamic subclasses use the shared helper

- **WHEN** a new dynamic element subclass needs synchronous refresh
- **THEN** it SHALL use the shared helper without duplicating bridging logic

### Requirement: Synchronous refresh dispatch shall not block the event loop in the Pyodide environment [REQ-ELEM-012]

- **Boundary**: `contract`

In a Direct Pyodide browser, signal-driven refresh dispatched from a DOM event handler SHALL be scheduled on the event loop rather than blocking it, and failures SHALL be logged with a traceback. Outside the browser, refresh SHALL complete synchronously before returning.

#### Scenario: [Contract] Signal-driven refresh from a DOM event handler completes in Pyodide

- **WHEN** a repeat, switch, or markdown-for refresh is dispatched from a DOM event handler in the browser
- **THEN** the refresh SHALL run to completion on the event loop without a blocking-loop error
- **AND** a failed refresh SHALL log a formatted traceback instead of surfacing as an uncaught page error

#### Scenario: [Contract] Refresh remains synchronous outside Pyodide

- **WHEN** synchronous refresh runs outside the browser with a running event loop
- **THEN** the refresh SHALL complete before the dispatch returns

### Requirement: Pre-rendered DOM nodes shall be reused during hydration via adopt-and-hydrate [REQ-ELEM-013]

- **Boundary**: `contract`

With hydration enabled, rendering SHALL adopt a matching prerendered node instead of creating one, falling back to normal creation when none matches. Attribute and text writes SHALL occur only for differing values; adopted elements SHALL still complete one hydration render.

#### Scenario: [Contract] Matching prerendered element is adopted

- **WHEN** hydration finds a prerendered node with a matching tag
- **THEN** the existing node SHALL be adopted and SHALL NOT be created or mounted again
- **AND** attributes SHALL match current element state

#### Scenario: [Contract] Hydration fallback creates the node exactly once

- **WHEN** no matching prerendered node exists, or its tag mismatches
- **THEN** exactly one node SHALL be created, recorded as the element node, and initialized once

#### Scenario: [Contract] Identical attributes are not rewritten

- **WHEN** prerendered attribute values match current state
- **THEN** no attribute write SHALL occur for matching attributes
- **AND** an attribute resolved to `None` SHALL still be removed if present

#### Scenario: [Contract] Differing attributes are rewritten selectively

- **WHEN** a prerendered attribute differs from current state
- **THEN** only the differing attributes SHALL be written and matching ones SHALL remain untouched

#### Scenario: [Contract] Prerendered text nodes are adopted and stay reactive

- **WHEN** a text element adopts a prerendered text node
- **THEN** matching text SHALL NOT be rewritten and differing text SHALL be updated
- **AND** later reactive changes SHALL update the adopted node with no visible flash

#### Scenario: [Contract] Prerendered routed content under a dynamic container is reused

- **WHEN** prerendered routed content matches the client tree during hydration
- **THEN** its DOM nodes SHALL be adopted with zero removals for the matching content

#### Scenario: [Contract] Raw-HTML wrapper with matching content is adopted

- **WHEN** a raw-HTML wrapper tag and content match the prerendered node
- **THEN** the wrapper SHALL be adopted without rewriting content or recreating children
- **AND** no mismatch record SHALL be created

### Requirement: Hydration SHALL normalize parser-merged text nodes to element-tree granularity before index-based adoption [REQ-ELEM-014]

- **Boundary**: `contract`

Before index-based adoption, hydration SHALL normalize text runs: parser-merged adjacent text nodes SHALL be split at each expected boundary, fragmented adjacent text nodes with matching total text SHALL be coalesced, and empty children SHALL receive their own nodes. Mismatches SHALL halt normalization for the container without raising.

#### Scenario: [Contract] Merged adjacent text is split for adoption

- **WHEN** the parser merged consecutive text children into one DOM text node
- **THEN** the node SHALL be split at cumulative expected-text boundaries so each child adopts its own node
- **AND** later positioning SHALL observe a 1:1 element-to-DOM correspondence

#### Scenario: [Contract] No merge leaves the DOM untouched

- **WHEN** DOM children already correspond 1:1 to the element tree
- **THEN** no text split SHALL occur and adoption SHALL proceed as before

#### Scenario: [Contract] Multiple merged runs are all normalized

- **WHEN** two text runs separated by an element were each merged by the parser
- **THEN** both runs SHALL be split, with the second aligned after the first split

#### Scenario: [Contract] Trailing empty text children receive their own nodes

- **WHEN** a run ends in empty text children merged into preceding text
- **THEN** each empty child SHALL adopt its own empty text node

#### Scenario: [Contract] All-empty runs with no DOM node are materialized

- **WHEN** a run has only empty children and no DOM text node at its position
- **THEN** one empty prerendered text node per child SHALL be inserted before adoption

#### Scenario: [Contract] Astral text is split at UTF-16 boundaries

- **WHEN** a run splits non-BMP text merged into one node
- **THEN** the split SHALL occur at the UTF-16 code-unit boundary with correct text per child

#### Scenario: [Contract] Content mismatch falls back without mis-splitting

- **WHEN** merged DOM text differs from the run expected concatenation
- **THEN** splitting SHALL be skipped, normalization SHALL halt for the container, and a text mismatch SHALL be recorded
- **AND** no exception SHALL propagate

#### Scenario: [Contract] A non-text node at a text-run position is a structural mismatch

- **WHEN** a non-text node occupies a text-run position
- **THEN** a tag mismatch expecting text SHALL be recorded with the owning component ID when known
- **AND** normalization SHALL halt for the remainder of the container

#### Scenario: [Contract] Keyed dict loop with composite bodies hydrates and reconciles

- **WHEN** dict-loop item bodies interleave elements and text in prerendered HTML
- **THEN** every item SHALL normalize its merged text
- **AND** a later key reorder SHALL reconcile to correct positions with no empty or leftover nodes

#### Scenario: [Contract] Fragmented text nodes are coalesced and re-split

- **WHEN** adjacent DOM text nodes total the expected text but boundaries differ from the element tree
- **THEN** the nodes SHALL be coalesced (retaining prerendered status) and split at expected boundaries
- **AND** adoption SHALL proceed with no mismatch record and siblings aligned

#### Scenario: [Contract] Already-aligned run ignores a trailing stray text node

- **WHEN** a run already matches its DOM prefix 1:1 and a stray text node follows
- **THEN** matched nodes SHALL be left untouched
- **AND** excess-node handling SHALL report the structural count mismatch as before

### Requirement: Adopting an existing DOM node shall update attributes and register reactions [REQ-ELEM-015]

- **Boundary**: `contract`

Adoption SHALL bind the existing node as the element node without mounting it, mark it framework-managed, remove stale attributes, set only differing attributes, and register reactive callbacks, handlers, and node references.

#### Scenario: [Contract] Adopting a prerendered div element

- **WHEN** adoption binds an existing `div` node
- **THEN** the node SHALL be recorded as the element node and marked framework-managed
- **AND** stale attributes SHALL be removed, differing attributes set, and callbacks and handlers registered
- **AND** no mount insertion SHALL occur

### Requirement: Text adoption shall update changed text content [REQ-ELEM-016]

- **Boundary**: `contract`

Text adoption SHALL bind the existing text node without recreating it, writing the text only when it differs from the element value.

#### Scenario: [Contract] Adopting prerendered text with matching and differing content

- **WHEN** adoption binds a text node whose content matches
- **THEN** the node SHALL be bound with no text write
- **WHEN** the content differs
- **THEN** the text SHALL be updated to the element value on the bound node

### Requirement: Detachment shall release Python-side resources without removing the DOM node [REQ-ELEM-017]

- **Boundary**: `contract`

When a new element adopts an existing node, the previous element SHALL release handler proxies, reactive callbacks, and node references without removing the DOM node from the document.

#### Scenario: [Contract] Detaching from an adopted DOM node during patching

- **WHEN** an old element node is adopted by a new element during patching
- **THEN** handler proxies SHALL be destroyed, reactive callbacks removed, and references cleared
- **AND** the DOM node itself SHALL remain in the document

### Requirement: Branch patching shall support node reuse across conditional branches [REQ-ELEM-018]

- **Boundary**: `contract`

Branch patching SHALL compare old and new children pairwise: same-tag elements and text elements SHALL adopt matching nodes, unmatched old elements SHALL be removed, and only unadopted new children SHALL render. Dynamic pairs SHALL NOT patch; differing static subtrees SHALL replace.

#### Scenario: [Contract] Patching children with matching tag names

- **WHEN** old and new children share tag names at matching positions
- **THEN** matching nodes SHALL be adopted and only unadopted new children SHALL render

#### Scenario: [Contract] Patching children with unmatched elements

- **WHEN** old elements have no matching new element
- **THEN** the unmatched old elements SHALL be removed

#### Scenario: [Contract] Patchability by element kind

- **WHEN** patchability is checked for two same-tag elements
- **THEN** the result SHALL be patchable
- **WHEN** checked for a dynamic pair
- **THEN** the result SHALL NOT be patchable

#### Scenario: [Contract] Differing static subtrees with the same root tag are replaced

- **WHEN** old and new static subtrees share a root tag but differ inside, or one is a regular dynamic element
- **THEN** the old subtree SHALL be removed and the new subtree rendered without stale interior nodes

#### Scenario: [Contract] Identical static subtrees reuse the adopted root node

- **WHEN** two static subtrees share root tag and template identity
- **THEN** the existing root node SHALL be adopted and patched

#### Scenario: [Contract] Repositioning with preceding siblings uses the global offset

- **WHEN** a child is repositioned inside a dynamic element that has preceding siblings
- **THEN** the child SHALL be placed at the dynamic-element offset plus its local index
- **AND** preceding sibling nodes SHALL keep their positions

### Requirement: Repositioning shall recover detached DOM nodes [REQ-ELEM-019]

- **Boundary**: `contract`

Repositioning SHALL recover a node detached by external code by resolving the parent DOM node from the element tree and reinserting at the target index, appending past the end. If no parent resolves, repositioning SHALL be a no-op without error. Dynamic elements SHALL be excluded.

#### Scenario: [Contract] Repositioning a text node detached by external code

- **WHEN** external code removed a text node from the DOM and repositioning runs
- **THEN** the node SHALL be reinserted at the correct position via the tree-resolved parent
- **AND** an out-of-range index SHALL append at the end

#### Scenario: [Contract] Repositioning a node already in the DOM

- **WHEN** the node still has a DOM parent
- **THEN** the existing parent SHALL be used directly, preserving prior behavior

### Requirement: Conditional rendering shall reuse DOM nodes when branches share structure [REQ-ELEM-020]

- **Boundary**: `contract`

When a conditional branch changes, switch refresh SHALL patch old against new children so matching DOM nodes are adopted instead of recreated. Patched components SHALL still render so lifecycle hooks fire, and deferred after-rendering SHALL be preserved.

#### Scenario: [Contract] Switching between branches with shared structure

- **WHEN** the condition changes and both branches share tag names at matching positions
- **THEN** matching DOM nodes SHALL be adopted rather than recreated
- **AND** deferred after-rendering SHALL be preserved

#### Scenario: [Contract] Switching between branches with different structure

- **WHEN** the condition changes to an entirely different structure
- **THEN** old elements SHALL be removed and new elements SHALL be created

### Requirement: Event handlers shall propagate user interactions to Python [REQ-ELEM-021]

- **Boundary**: `end-user`

Elements SHALL accept `@event_name` handlers; in the browser each handler SHALL be proxied to Python and invoked with the DOM event when the event fires.

#### Scenario: [EndUser] Handling a button click

- **WHEN** a developer attaches a click handler to a button and the button is clicked
- **THEN** the Python handler SHALL be invoked with the DOM event object

### Requirement: Mounting shall recover detached nodes when already mounted [REQ-ELEM-022]

- **Boundary**: `contract`

Mounting SHALL handle four states: first mount inserts at the target index; remount after detachment replaces the placeholder; already-mounted in-DOM nodes are skipped; mounted-but-detached nodes are reinserted, with no effect on dynamic elements. Mounted state SHALL be true after mounting.

#### Scenario: [Contract] First-time mount inserts at the target index

- **WHEN** mounting runs for a never-mounted node with a parent present
- **THEN** the node SHALL be inserted at its index and marked mounted

#### Scenario: [Contract] Remount after detachment replaces the placeholder

- **WHEN** mounting runs after detachment with a remount placeholder set
- **THEN** the node SHALL replace the placeholder, the placeholder SHALL be cleared, and the node SHALL be marked mounted

#### Scenario: [Contract] Mounting skips a node already in the DOM

- **WHEN** mounting runs on a mounted node that still has a DOM parent
- **THEN** no DOM operation SHALL occur and mounted state SHALL remain true

#### Scenario: [Contract] Mounting recovers a detached node after external mutation

- **WHEN** mounting runs on a mounted node with no DOM parent
- **THEN** the node SHALL be reinserted at its index, appending past the end
- **AND** dynamic-element rendering SHALL be unaffected

### Requirement: NewLine shall not remove framework-managed DOM nodes [REQ-ELEM-023]

- **Boundary**: `contract`

A line-break element at a mismatched sibling position SHALL remove the existing node only when it is not framework-managed; framework-managed nodes SHALL be preserved for their owning elements during navigation patching.

#### Scenario: [Contract] NewLine preserves an adopted framework node during navigation

- **WHEN** patching shifts siblings so a line-break position holds a framework-managed `div`
- **THEN** that node SHALL NOT be removed and SHALL remain in the DOM

#### Scenario: [Contract] NewLine still removes unmanaged nodes

- **WHEN** the node at the line-break position is not framework-managed and is not a line break
- **THEN** the node SHALL be removed

### Requirement: Fresh node initialization shall not remove framework-managed sibling nodes [REQ-ELEM-024]

- **Boundary**: `contract`

Fresh initialization SHALL remove a node at the target index only when it is not framework-managed; framework-managed siblings SHALL be left in place with the fresh node inserted at its index. Non-matching prerendered nodes SHALL still be removed and recreated.

#### Scenario: [Contract] List refreshes preserve following siblings

- **WHEN** an unkeyed loop appends, or a dict loop inserts a key, before a static sibling
- **THEN** the new items SHALL render and the following sibling SHALL remain at its position

#### Scenario: [Contract] Branch toggles and markdown appends preserve following siblings

- **WHEN** a non-patchable if-branch toggles, or a markdown-for list gains its first item, before a static sibling
- **THEN** the incoming content SHALL render and the following sibling SHALL remain present

#### Scenario: [Contract] Prerendered tag mismatch is still discarded

- **WHEN** hydration finds a prerendered node whose tag mismatches the element
- **THEN** the prerendered node SHALL be removed and a fresh node SHALL be created

### Requirement: DynamicElement hydration shall schedule via AsyncSchedulerPort [REQ-ELEM-025]

- **Boundary**: `contract`

Dynamic hydration SHALL schedule unmounted-child rendering through the async scheduler port, track the task, and log failures through the logging facility instead of untracked direct scheduling.

#### Scenario: [Contract] Hydrating an unmounted child via the scheduler port

- **WHEN** dynamic hydration encounters an unmounted child
- **THEN** its render SHALL be scheduled via the scheduler port and tracked
- **AND** completion SHALL untrack the task and log any failure

### Requirement: Suspense shall schedule browser resolution via AsyncSchedulerPort [REQ-ELEM-026]

- **Boundary**: `contract`

Suspense browser rendering and hydration SHALL schedule async resolution through the async scheduler port and track the returned task.

#### Scenario: [Contract] Suspense schedules resolution via the scheduler port

- **WHEN** browser rendering determines children have unresolved async setup
- **THEN** the resolution SHALL be scheduled via the scheduler port and tracked
- **WHEN** hydration determines children lack resolved data
- **THEN** the resolution SHALL likewise be scheduled via the port and tracked

### Requirement: ElementAbstract shall expose a children collection for uniform tree-walking [REQ-ELEM-027]

- **Boundary**: `api`

The common element base SHALL declare a children collection so tree-walking code can recurse through the base type without narrowing; leaf elements SHALL expose an empty, never-mutated collection. Runtime child behavior SHALL be unchanged.

#### Scenario: [API] Suspense collection and hydration checks recurse through the base type

- **WHEN** async collection or hydration resolution checks walk a subtree typed by the base type
- **THEN** children SHALL be readable on every node without narrowing
- **AND** static type checking SHALL report no missing-attribute error

#### Scenario: [API] Leaf element inherits an empty non-mutated children collection

- **WHEN** a text (leaf) element is created
- **THEN** its children collection SHALL be empty and framework code SHALL NOT append to or replace it

### Requirement: Form elements shall support `:bind` two-way binding [REQ-ELEM-028]

- **Boundary**: `api`

`:bind` SHALL two-way bind a writable signal to supported form elements (text-like inputs, number, range, checkbox, radio, textarea, select) by expanding at construction into a bound attribute plus an event write-back. The `:bind` key SHALL NOT reach the DOM.

#### Scenario: [API] Text input two-way binding

- **WHEN** a text input binds a signal holding `"hello"`
- **THEN** the `value` attribute SHALL render `"hello"` with no `:bind` attribute in the DOM
- **WHEN** the user types
- **THEN** the signal SHALL become the entered value
- **WHEN** the signal is set to `"world"`
- **THEN** the DOM attribute SHALL update

#### Scenario: [API] Range input two-way binding

- **WHEN** a range input binds a numeric signal holding `0` or `0.5`
- **THEN** the `value` attribute SHALL render `"0"` or `"0.5"` and user input events SHALL update the signal to the parsed numeric value

#### Scenario: [API] Checkbox binding

- **WHEN** a checkbox binds a false boolean signal
- **THEN** `checked` SHALL reflect the signal
- **AND** on change the signal SHALL become the checkbox state

#### Scenario: [API] Radio group binding

- **WHEN** two radios share one signal with values `"a"` and `"b"`
- **THEN** the radio whose value equals the signal SHALL be checked
- **WHEN** the second radio fires change with checked true
- **THEN** the signal SHALL become `"b"` and the first radio SHALL uncheck reactively

#### Scenario: [API] Template radio value compared as string

- **WHEN** a template radio with `value="1"` binds an integer signal `1`
- **THEN** the radio SHALL NOT be checked, because the template value compares as a string
- **AND** the element API form with a non-string value SHALL compare without coercion

#### Scenario: [API] Select two-way binding

- **WHEN** a select binds a signal holding `"a"`
- **THEN** the select `value` SHALL render `"a"`
- **WHEN** the user picks the second option
- **THEN** the signal SHALL become `"b"` on change, and programmatic sets SHALL update the selection

#### Scenario: [API] Multiple select rejected

- **WHEN** a multiple select with `:bind` is constructed
- **THEN** `WebComPyException` SHALL be raised stating multiple selects are unsupported

#### Scenario: [API] SSR renders bound attribute only

- **WHEN** a bound element renders on the server
- **THEN** the HTML SHALL contain the bound attribute with the initial signal value
- **AND** no event registration SHALL occur server-side

### Requirement: `:bind` write-back for number inputs shall convert to the Signal's numeric type [REQ-ELEM-029]

- **Boundary**: `api`

Write-back for `number` and `range` inputs SHALL convert parseable text to `int` when the signal holds an integer (excluding `bool`), else `float` (so `"42"` becomes `42.0` on a `float` signal), preserving numeric `0`/`0.0`. Under Option-C, empty or unparseable text SHALL leave the signal unchanged, preserve DOM text, mark any bound `Field` dirty with parse-error state; valid input clears it even if unchanged (`5 -> "" -> "5"`).

#### Scenario: [API] Integer conversion

- **WHEN** a user enters `"42"` or `"0"` in a `number` or `range` input bound to an integer signal
- **THEN** the signal SHALL become integer `42` or `0`

#### Scenario: [API] Float conversion

- **WHEN** a user enters `"1.25"`, `"0.0"`, or `"42"` in a `number` or `range` input bound to a float signal
- **THEN** the signal SHALL become float `1.25`, `0.0`, or `42.0`

#### Scenario: [API] Empty input skipped

- **WHEN** the user clears a number input bound to signal `5`
- **THEN** the signal SHALL remain `5`

#### Scenario: [API] Unparseable input sets Option-C error and recovers on same value

- **WHEN** the user clears a number input or enters `"-"` while bound to `Field(Signal(5))` and then enters `"5"`
- **THEN** the signal SHALL remain `5`, DOM text SHALL remain `""` or `"-"` with `dirty` and parse-error invalid state, and entering `"5"` SHALL clear the parse error

### Requirement: `:bind` shall validate the Signal kind and value type at construction time [REQ-ELEM-030]

- **Boundary**: `api`

`:bind` SHALL require a writable signal and SHALL validate its value type per element (string for text-like, textarea, select; numeric for `number` and `range`; boolean for checkbox; static value for radio; static type attribute). Violations SHALL raise `WebComPyException`.

#### Scenario: [API] Computed and non-writable values rejected

- **WHEN** `:bind` receives a computed, read-only, reactive collection, or non-signal value
- **THEN** `WebComPyException` SHALL be raised stating a writable signal is required

#### Scenario: [API] Value-type mismatch rejected naming the required type

- **WHEN** a checkbox binds a string signal or a `range` input binds a string signal
- **THEN** `WebComPyException` SHALL be raised naming the required type (`bool` or numeric)

#### Scenario: [API] Select with non-string signal rejected

- **WHEN** a select binds a boolean signal
- **THEN** `WebComPyException` SHALL be raised naming the required type `str`

#### Scenario: [API] Radio without static value rejected

- **WHEN** a radio without a `value` attribute uses `:bind`
- **THEN** `WebComPyException` SHALL be raised stating a static `value` attribute is required

#### Scenario: [API] Dynamic type attribute rejected

- **WHEN** an input combines a reactive `type` attribute with `:bind`
- **THEN** `WebComPyException` SHALL be raised stating a static `type` attribute is required

### Requirement: `:bind` shall reject invalid target elements and conflicting attributes [REQ-ELEM-031]

- **Boundary**: `api`

`:bind` on unsupported elements (including `option`), with a duplicate bound attribute, or with textarea text content SHALL raise `WebComPyException`. An explicit handler for the binding event SHALL run after the write-back.

#### Scenario: [API] Option rejected

- **WHEN** an option element uses `:bind`
- **THEN** `WebComPyException` SHALL be raised naming the supported elements

#### Scenario: [API] Conflicting value attribute rejected

- **WHEN** a text input combines an explicit `value` with `:bind`
- **THEN** `WebComPyException` SHALL be raised stating the conflict

#### Scenario: [API] Conflicting textarea text content rejected

- **WHEN** a textarea combines explicit text content with `:bind`
- **THEN** `WebComPyException` SHALL be raised stating the conflict

#### Scenario: [API] User handler chained after binding

- **WHEN** a bound input also has a user input handler and the user types
- **THEN** the signal SHALL update first and the user handler SHALL run after

### Requirement: `:bind` shall accept Field objects [REQ-ELEM-032]

- **Boundary**: `api`

`:bind` SHALL accept a form Field: binding SHALL use its value signal with unchanged rules, SHALL set dirty before each write-back, and SHALL set touched on blur before any user blur handler.

#### Scenario: [API] Field accepted on text input

- **WHEN** a text input binds a Field wrapping a signal
- **THEN** the input SHALL two-way bind exactly as if the signal were passed directly

#### Scenario: [API] Interaction state wiring

- **WHEN** the user types in a Field-bound input and then blurs
- **THEN** dirty SHALL be true after the first keystroke and touched SHALL be true after the blur

#### Scenario: [API] Field type discipline

- **WHEN** a checkbox binds a Field wrapping a non-boolean signal
- **THEN** `WebComPyException` SHALL be raised naming the required type

### Requirement: Event-handler invocation shall be wrapped for error routing [REQ-ELEM-033]

- **Boundary**: `contract`

Event-handler invocation SHALL route sync and async handler exceptions into the error propagation walk from the attached element (boundary handler, app error handler, or log) instead of escaping uncaught. Proxy creation and destruction lifecycle SHALL be unchanged.

#### Scenario: [Contract] Sync handler error is routed

- **WHEN** a sync click handler raises
- **THEN** the exception SHALL NOT escape the browser proxy uncaught
- **AND** it SHALL reach the propagation walk, and removal SHALL still destroy its proxy

#### Scenario: [Contract] Async handler error is routed identically

- **WHEN** an async handler coroutine raises
- **THEN** the error SHALL enter the same propagation walk as a sync error

### Requirement: Adopted children of dynamic containers shall complete a hydration render [REQ-ELEM-034]

- **Boundary**: `contract`

Every adopted child of a hydrated dynamic container SHALL complete exactly one hydration render establishing reactive registrations, except an adopted pure static-subtree element whose adoption already completed all work. Hydration renders SHALL NOT insert or remove nodes for matching content.

#### Scenario: [Contract] Hydration render is neutral for matching content

- **WHEN** adopted dynamic-container children complete hydration rendering after SSR with matching content
- **THEN** no node SHALL be inserted or removed
- **AND** reactive registrations and rendered-branch state SHALL be established

#### Scenario: [Contract] Adopted pure static element skips redundant scheduling

- **WHEN** an adopted pure static-subtree element has no reactive attributes, handlers, reference, or binding
- **THEN** scheduling a hydration render for it MAY be omitted
- **AND** its subtree SHALL remain intact with zero mismatch records

#### Scenario: [Contract] Reactive behavior works after adopting a hydrated switch

- **WHEN** an adopted switch condition flips after hydration
- **THEN** the DOM SHALL update to the new branch, reusing nodes when structure matches

#### Scenario: [Contract] Adopted switch branch with a nested dynamic element stays wired

- **WHEN** an adopted switch branch contains a repeat over transferred data
- **THEN** the subtree SHALL complete exactly one hydration render without cancellation
- **AND** later list mutations SHALL update the DOM

#### Scenario: [Contract] Refresh outside hydration keeps mounted-skip behavior

- **WHEN** a dynamic container refreshes after hydration from a signal change
- **THEN** mounted children SHALL NOT be re-rendered merely for being mounted

### Requirement: Repeat shall preserve adopted SSR children on the first hydration refresh [REQ-ELEM-035]

- **Boundary**: `contract`

The first refresh of a hydrated repeat SHALL preserve adopted children: reposition them to the current sequence, rebuild the key map, and render only children without an adopted node. Later refreshes SHALL follow normal keyed reconciliation.

#### Scenario: [Contract] Repeat over transferred list preserves SSR nodes

- **WHEN** first hydration refresh runs for a repeat whose children were adopted from SSR
- **THEN** adopted nodes SHALL remain in the document and the key map SHALL match the sequence

#### Scenario: [Contract] Repeat mutation after hydration reconciles

- **WHEN** the transferred list is mutated after hydration
- **THEN** the DOM SHALL reconcile to the new sequence with key-based reuse as before

#### Scenario: [Contract] Partial SSR coverage preserves matched nodes

- **WHEN** SSR covered only a subset of items or mismatched one tag
- **THEN** matched adopted nodes SHALL remain and missing positions SHALL be created to match the sequence

### Requirement: Switch shall inherit the rendered branch from SSR content during hydration [REQ-ELEM-036]

- **Boundary**: `contract`

Hydrated switch SHALL initialize its rendered-branch state from prerendered content so a first refresh with unchanged condition does not regenerate the branch; a changed condition SHALL patch to the new branch.

#### Scenario: [Contract] First refresh with unchanged condition does not regenerate

- **WHEN** hydration completes and a refresh runs with the SSR branch still active
- **THEN** adopted branch nodes SHALL remain in the document

#### Scenario: [Contract] Condition changed after hydration patches to the new branch

- **WHEN** the condition changes after hydration to a different branch
- **THEN** the DOM SHALL switch via patching, reusing matching single-node branches

### Requirement: Hydration mismatches shall be recorded with recovery or repair [REQ-ELEM-037]

- **Boundary**: `contract`

Hydration SHALL record divergences by class: text, attribute, and raw-HTML mismatches SHALL be patched in place; tag and node-count mismatches SHALL be repaired by replacement. Each record SHALL carry class, expected, actual, and owner component ID when known; records SHALL be aggregated, not emitted individually.

#### Scenario: [Contract] Recoverable text mismatch is patched and recorded

- **WHEN** an adopted text node content differs from expected text
- **THEN** the content SHALL be updated, a text record SHALL be created, and no node SHALL be removed

#### Scenario: [Contract] Structural tag mismatch is repaired and recorded

- **WHEN** a prerendered node tag differs at the same position
- **THEN** the stale node SHALL be removed, the expected node created, and a tag record created

#### Scenario: [Contract] Recoverable raw-HTML mismatch is patched and recorded

- **WHEN** an adopted raw-HTML wrapper content differs from the rendered value
- **THEN** the wrapper content SHALL be updated, a raw-HTML record created, and the wrapper preserved

#### Scenario: [Contract] Leaf records carry the owning component ID

- **WHEN** a text, raw-HTML, or line-break leaf records a mismatch
- **THEN** the record owner SHALL equal the owning component resolved via ancestors
- **AND** an unresolvable chain SHALL yield an empty owner without raising

#### Scenario: [Contract] Matching content produces no records

- **WHEN** prerendered content fully matches the client tree
- **THEN** no mismatch records SHALL be created

#### Scenario: [Contract] Excess prerendered children yield a single node-count record

- **WHEN** a container has excess prerendered children beyond the element tree
- **THEN** exactly one node-count record SHALL capture expected and pre-cleanup actual counts
- **AND** all excess nodes SHALL be removed

### Requirement: Hydration shall consume Teleport SSR blocks exactly once [REQ-ELEM-038]

- **Boundary**: `contract`

Hydration SHALL consume each server-emitted Teleport block exactly once: claim it exclusively under the target, remove markers and enclosed nodes, and mount children live at the reclaimed slot. Unmatched teleports SHALL self-mount with a warning; identifiable unconsumed blocks of destroyed teleports SHALL be swept; sibling indices SHALL be preserved.

#### Scenario: [Contract] Server-emitted dropdown is consumed without duplication

- **WHEN** SSR HTML contains one teleport block under the body for a navbar dropdown
- **THEN** after hydration the dropdown nodes SHALL exist exactly once, client-managed
- **AND** neither markers nor original server copies SHALL remain under the body

#### Scenario: [Contract] Stale HTML falls back to self-mount

- **WHEN** hydration runs against HTML with no teleport blocks
- **THEN** each teleport SHALL warn and mount via its self-render path
- **AND** exactly one live copy of each subtree SHALL exist

#### Scenario: [Contract] Claimed ordinal is not double-consumed

- **WHEN** two teleports share a target with ordinals 0 and 1
- **THEN** the first SHALL claim ordinal 0 and the second ordinal 1, with no double consumption

#### Scenario: [Contract] Destruction during hydration sweeps unconsumed blocks

- **WHEN** an error boundary replaces a hydrated-but-unconsumed teleport with an identifiable block
- **THEN** the server block SHALL be removed and no orphaned duplicate SHALL remain

### Requirement: Elements shall destroy only framework-owned signals on teardown and detachment [REQ-ELEM-039]

- **Boundary**: `contract`

Elements SHALL destroy only framework-owned signals (template and binding derived values, internal computeds, transferable component signals) on teardown or detachment; caller-supplied signals, computeds, and reactive collections SHALL retain dependency edges. Each framework-derived value SHALL have at most one owner.

#### Scenario: [Contract] Repeat preserves caller values across conditional unmount and remount

- **WHEN** a repeat over caller computed, list, and dict values unmounts inside a conditional and remounts
- **THEN** caller values SHALL retain upstream edges while unmounted and update the DOM after remount

#### Scenario: [Contract] Text and raw-HTML preserve caller computed across patching and unmount

- **WHEN** text or raw-HTML bound to a caller computed is detached in switch patching or unmounted
- **THEN** the caller value SHALL retain producer edges and keep delivering updates

#### Scenario: [Contract] Switch preserves caller condition and case list on unmount

- **WHEN** a switch backed by caller reactive condition or case-list values unmounts
- **THEN** those caller values SHALL remain intact with producer edges preserved

#### Scenario: [Contract] RouterLink preserves caller inputs and cleans internal computeds

- **WHEN** a router link with caller reactive inputs refreshes or unmounts
- **THEN** caller inputs SHALL remain intact and internal link computeds SHALL be destroyed on unmount

#### Scenario: [Contract] RouterView cleans its internal match computed on unmount

- **WHEN** a router view unmounts
- **THEN** its internal match computed SHALL detach from the current route match

#### Scenario: [Contract] MarkdownFor preserves caller iterable without duplicate allocation

- **WHEN** a markdown-for over a caller iterable unmounts, or over an expression computed is reparented
- **THEN** the caller iterable SHALL retain producer edges
- **AND** no second framework computed SHALL be allocated, and any framework computed SHALL detach once on unmount

#### Scenario: [Contract] Component interpolated props survive inner unmounts

- **WHEN** an inner element unmounts while the child component stays mounted, then the component unmounts
- **THEN** the framework-synthesized prop computed SHALL survive the inner unmount and be destroyed at component unmount

#### Scenario: [Contract] Framework-owned computeds detach from upstream on unmount

- **WHEN** an element with framework-owned template, binding, or internal computeds unmounts
- **THEN** those computeds SHALL be destroyed leaving zero lingering consumer edges on user signals

#### Scenario: [Contract] Observed props dict is excluded from transfer members

- **WHEN** a custom-element component with observed attributes initializes
- **THEN** its observed-props dict SHALL NOT appear in transfer members or transferred data

### Requirement: Element child initialization and belonging-component lookup shall avoid quadratic traversal [REQ-ELEM-040]

- **Boundary**: `contract`

Child appends and initialization SHALL avoid rescanning all siblings or cumulative node counts per operation, and belonging-component lookup SHALL resolve the current owner after reparenting. Positions and owner IDs SHALL stay correct at any child count, including zero and multi-node children.

#### Scenario: [Contract] Appending many sibling children keeps cumulative positions

- **WHEN** 2,000 child elements are appended sequentially to a container
- **THEN** positions SHALL increment by cumulative node counts matching the final child

#### Scenario: [Contract] Replacing children with non-unit node counts succeeds

- **WHEN** children with zero or multi-node counts are replaced during initialization
- **THEN** all prior children SHALL be removed without error or leftovers

#### Scenario: [Contract] Reparenting resolves the new owning component

- **WHEN** a subtree previously resolved under component A is reparented under component B
- **THEN** lookup SHALL return component B, not a stale cached owner

### Requirement: Static-subtree elements shall materialize DOM in bulk while lazily expanding Python children on inspection [REQ-ELEM-041]

- **Boundary**: `contract`

A static-subtree element SHALL bulk-create its DOM subtree through the port hook without Python child objects or excess trimming. Hydration SHALL adopt only the root; Python children SHALL materialize on first access or mutation.

#### Scenario: [Contract] Bulk creation renders descendants without Python allocation or trimming

- **WHEN** a static-subtree element renders
- **THEN** descendant DOM nodes SHALL be produced in bulk with no intermediate Python child objects
- **AND** descendants SHALL NOT be trimmed

#### Scenario: [Contract] Root-only hydration adoption skips descendant traversal

- **WHEN** hydration runs on a static-subtree element whose root tag matches
- **THEN** only the root SHALL be adopted with diff-only root attribute updates
- **AND** descendants SHALL remain intact without per-child walks or text normalization

#### Scenario: [Contract] Inspecting or mutating children lazily materializes Python children

- **WHEN** code reads or mutates children of a static-subtree element before or after mounting
- **THEN** the Python child subtree SHALL expand once transparently
- **AND** mounted DOM children SHALL be adopted so later renders stay consistent

### Requirement: DOM references shall allow direct access to browser DOM nodes [REQ-ELEM-042]

- **Boundary**: `api`

`DomNodeRef` passed as `:ref` SHALL expose the bound node via `ref.element` for imperative calls after rendering, and `await ref.get_bounding_client_rect()` SHALL return a `BoundingClientRect` (`x`, `y`, `width`, `height`, `top`, `right`, `bottom`, `left` floats) from live layout, raising `WebComPyException` when unbound.

#### Scenario: [API] Focusing an input element via its reference

- **WHEN** a developer passes a `DomNodeRef` as `:ref` on an input and the element renders
- **THEN** `ref.element` SHALL return the actual bound DOM node and `ref.element.focus()` SHALL focus it in the browser

#### Scenario: [API] Measuring layout via bounding rect

- **WHEN** `await ref.get_bounding_client_rect()` is awaited on a mounted element in the browser
- **THEN** the returned `BoundingClientRect` SHALL expose float values matching the live layout box for all eight fields
- **WHEN** `ref` is unbound
- **THEN** `WebComPyException` SHALL be raised

### Requirement: Elements shall accept the `:preserve_children` attribute [REQ-ELEM-043]

- **Boundary**: `api`

An element SHALL accept a literal-boolean `:preserve_children` attribute extracted like `:ref` (default false, never a DOM attribute); a reactive boolean SHALL NOT be extracted and SHALL be treated as an ordinary attribute. Dynamic elements SHALL NOT support the flag.

#### Scenario: [API] Setting :preserve_children on an element

- **WHEN** a developer sets `:preserve_children` to `True` on a code element
- **THEN** cleanup suppression SHALL be enabled for that element
- **AND** no preserve-children attribute SHALL appear in the rendered DOM

#### Scenario: [API] Default value when :preserve_children is not specified

- **WHEN** an element is created without `:preserve_children`
- **THEN** cleanup suppression SHALL be disabled by default

#### Scenario: [API] Component root element carries its own flag

- **WHEN** a component root element sets `:preserve_children` true
- **THEN** the root SHALL keep suppression for its own cleanup
- **AND** the custom-element wrapper SHALL NOT inherit the flag from the root

#### Scenario: [API] Reactive boolean is not extracted as :preserve_children

- **WHEN** a developer passes a reactive boolean as `:preserve_children`
- **THEN** suppression SHALL remain disabled and the key SHALL be treated as a regular attribute

### Requirement: Rendering and hydration shall skip child cleanup for preserved elements [REQ-ELEM-044]

- **Boundary**: `contract`

With `:preserve_children` true, render and hydration SHALL skip excess-child cleanup while rendering managed children normally; with false (default) cleanup SHALL run as before. The flag SHALL have no effect on dynamic elements and SHALL NOT propagate to parents.

#### Scenario: [Contract] Render preserves externally managed and managed children

- **WHEN** a preserved element renders with externally injected spans and managed children
- **THEN** all managed children SHALL render normally
- **AND** all external nodes SHALL remain, giving at least the managed-plus-external count

#### Scenario: [Contract] Render without the flag still cleans up

- **WHEN** an unpreserved element with injected external nodes renders
- **THEN** the external nodes SHALL be removed by cleanup

#### Scenario: [Contract] Hydrate preserves prerendered external nodes

- **WHEN** a preserved element hydrates and its server DOM already contains external spans
- **THEN** those spans SHALL remain after hydration

#### Scenario: [Contract] The flag is ignored on dynamic elements

- **WHEN** the flag is set on a dynamic element instance
- **THEN** it SHALL have no behavioral effect and SHALL NOT propagate to the parent

### Requirement: Dynamic elements shall support nesting within each other [REQ-ELEM-045]

- **Boundary**: `end-user`

Developers SHALL nest `repeat` and `switch` within each other at arbitrary depth (repeat in switch, switch in repeat templates, deeper) without exceptions, and reactive changes SHALL update only the affected nested subtree.

#### Scenario: [EndUser] Repeat inside switch branches

- **WHEN** a switch branch renders a repeat and the condition changes to the other repeat branch
- **THEN** the first repeat SHALL be fully removed including its reactive callbacks
- **AND** the second repeat SHALL be rendered

#### Scenario: [EndUser] Switch inside repeat template

- **WHEN** each repeat item renders a switch and one item active state changes
- **THEN** only that item switch SHALL update, without affecting other items

#### Scenario: [EndUser] Arbitrary nesting depth

- **WHEN** a repeat nests inside a switch inside another repeat
- **THEN** the innermost repeat SHALL render and respond to reactive changes

### Requirement: Nested dynamic elements shall resolve parents, clean up, and render on the server [REQ-ELEM-046]

- **Boundary**: `contract`

A nested dynamic element SHALL insert and remove its DOM nodes in the nearest non-dynamic ancestor node; parent refresh SHALL clean up nested subscriptions and nodes; server rendering SHALL emit nested items recursively in correct HTML order.

#### Scenario: [Contract] Nested element uses the nearest non-dynamic ancestor node

- **WHEN** a repeat nested in a switch inside a `div` renders
- **THEN** its items SHALL insert and remove within that `div` node

#### Scenario: [Contract] Branch replacement cleans up nested repeat subscriptions

- **WHEN** a switch branch containing a keyed repeat is replaced
- **THEN** the repeat reactive callbacks SHALL be cleaned up and its DOM nodes removed

#### Scenario: [Contract] Server rendering of repeat inside switch

- **WHEN** a switch with a repeat in its active branch renders to HTML on the server
- **THEN** the HTML SHALL contain the repeated items inside the switch branch

### Requirement: Hydration adoption shall claim only unclaimed prerendered nodes [REQ-ELEM-047]

- **Boundary**: `contract`

Hydration adoption and node initialization SHALL reuse a prerendered DOM node only when it has not already been claimed by the framework. Already-claimed prerendered siblings SHALL remain attached and untouched at their existing DOM position while a newly mounted node is created instead, and the prerendered-origin marker SHALL remain preserved on adopted nodes.

#### Scenario: [Contract] Empty-to-nonempty sibling switch preserves an adopted prerendered sibling

- **WHEN** an earlier sibling conditional container starts empty alongside a later sibling whose prerendered element is adopted during hydration, and the earlier conditional then transitions to render an element
- **THEN** the newly rendered element SHALL be created as a separate DOM node and inserted before the sibling
- **AND** the already-adopted prerendered sibling SHALL remain attached and unchanged with its original content and ownership

#### Scenario: [Contract] Leaf and Teleport initialization skip already-adopted prerendered siblings

- **WHEN** an element, text, line-break, raw-HTML, or Teleport node initializes or hydrates at a DOM index already holding an adopted prerendered node
- **THEN** the already-adopted node SHALL NOT be re-adopted or removed
- **AND** the prerendered-origin marker on the already-adopted node SHALL remain set

### Requirement: Low-level dict-based element APIs shall reside in lazy webcompy.elements.raw [REQ-ELEM-048]

- **Boundary**: `api`

`webcompy.elements.raw` SHALL expose every uppercase tag factory (`HtmlTags` uppercased plus `BR`), `TEXT`, `create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key`. `webcompy.elements` SHALL lazily load `raw`, omit `"raw"` from `__all__`, and exclude those symbols. `from webcompy.elements import raw`, `elements.raw`, and `from webcompy.elements.raw import ...` SHALL resolve to one module.

#### Scenario: [API] Direct and lazy access resolve to the same raw module

- **WHEN** a caller imports `webcompy.elements` in a fresh process without referencing `raw`, then accesses `from webcompy.elements import raw` and `import webcompy.elements.raw as raw_mod`
- **THEN** `webcompy.elements.raw` SHALL NOT be loaded before `raw` is accessed
- **AND** both references SHALL resolve to the identical module object regardless of import order

#### Scenario: [API] Raw module exposes uppercase catalog and dict-based helpers excluded from elements

- **WHEN** a caller inspects `webcompy.elements.raw.__all__` and `webcompy.elements.__all__`
- **THEN** `webcompy.elements.raw` SHALL expose every catalog uppercase factory (`A`..`WBR`, `BR`), `TEXT`, `create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key`
- **AND** `webcompy.elements` SHALL omit `"raw"`, uppercase tag factories, and those helpers from its top-level attributes and `__all__`

#### Scenario: [API] Raw dict-based helpers bind custom hyphenated DOM events

- **WHEN** a caller builds `raw.DIV({raw.event("sl-change"): handler}, "value")` or `raw.create_element("div", {raw.event("sl-change"): handler}, "value")`
- **THEN** both calls SHALL return `Element` instances registering a listener for `"sl-change"`

### Requirement: Elements SHALL propagate SVG and MathML XML namespaces across subtrees [REQ-ELEM-049]

- **Boundary**: `contract`

`<svg>`/`<math>` SHALL enter XML namespaces from HTML via `create_element_ns` (no bulk creation; direct `<svg><math>`/`<math><svg>` stay in parent XML), refusing cross-namespace hydration/patching. `<svg>`, `<math>`, and in-SVG `<foreignObject>` canonicalize casing; other XML keeps exact case. Standalone `<foreignObject>`, `<foreignObject>` children, `Component`, and remote `Teleport` use HTML (inline inherits). Mismatches report canonical tags.

#### Scenario: [Contract] SVG and MathML subtrees propagate XML namespaces and reset inside foreignObject

- **WHEN** an `<svg>` tree containing `<linearGradient>` (patched against `<lineargradient>`), `<a>` (hydrated and patched against HTML `<a>`), dynamic `<circle>`, static descendants, `<foreignObject><div><svg><path>`, uppercase `Element("SVG")` / `Element("FOREIGNOBJECT")` / `Element("MATH")`, standalone `<foreignObject>` outside `<svg>`, mixed-case HTML `Element("DIV")` patched to `Element("div")`, a `Transition`-wrapped SVG child, a `Component` host rendering a `<circle>` child, and remote/inline `Teleport`s plus direct `<svg><math>` and `<math><mrow><svg>` (without an intervening `<foreignObject>`) mount, hydrate (incl. tag mismatch), and patch
- **THEN** `<svg>`, `<foreignObject>` inside `<svg>`, and SVG nodes SHALL carry SVG namespace with canonical entry/reset casing (`svg`/`foreignObject`/`math`) and exact tag case for other XML nodes (bypassing bulk creation and refusing cross-case patch `linearGradient`↔`lineargradient`), refusing cross-namespace hydration adoption and patching between shared tags such as SVG `<a>` and HTML `<a>`, standalone `<foreignObject>`, `<foreignObject>` `<div>`, `Component` hosts, and the `<circle>` inside `Component` SHALL use HTML, nested `<svg><path>` SHALL re-enter SVG, remote `Teleport` SHALL use HTML while inline inherits, `Element("DIV")` SHALL patch `Element("div")`, `Transition` SHALL patch SVG children, hydration mismatches SHALL report canonical tags, `<math><mrow>` SHALL carry MathML, and direct `<svg><math>` SHALL stay in SVG (raw case) while direct `<math><svg>` SHALL stay in MathML (raw case)

### Requirement: Element factories SHALL accept non-HtmlTags XML tag names in static typing [REQ-ELEM-050]

- **Boundary**: `api`

`Element` and `webcompy.elements.raw.create_element` SHALL accept arbitrary non-`HtmlTags` XML tag names (e.g., `"linearGradient"`, `"mrow"`) without static type-checker diagnostics.

#### Scenario: [API] Non-HtmlTags XML tag names pass static typing in Element and create_element

- **WHEN** static type checking inspects `Element` and `webcompy.elements.raw.create_element` calls using `"svg"`, `"linearGradient"`, and `"mrow"`
- **THEN** static type checking SHALL report zero diagnostics for non-`HtmlTags` XML tag names
