# elements-testing Specification

## Purpose

Verification specification for element requirements: each requirement traces exactly one `REQ-ELEM-*` requirement to deterministic, environment-independent pass criteria, without wall-clock thresholds.

## Requirements


### Requirement: Unified render path verification [TEST-ELEM-001]

- **Traces**: `REQ-ELEM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser DOM port creation, server virtual port creation, bulk-hook absent per-child fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: port creation is called per tag in both environments, and hook-absent fallback yields the bulk structure.

#### Scenario: Traced requirement 001 holds
- **WHEN** the contract behavior for unified rendering is exercised through the DOM port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Mount root environments verification [TEST-ELEM-002]

- **Traces**: `REQ-ELEM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; server virtual mount node tag/id creation, browser selector query and prerendered attribute cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: server mount node carries tag and selector id; browser mount is located by selector.

#### Scenario: Traced requirement 002 holds
- **WHEN** the contract behavior for the mount root is exercised through the DOM port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Signal DOM update verification [TEST-ELEM-003]

- **Traces**: `REQ-ELEM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; reactive attribute binding update, reactive text content update on signal mutation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: attribute and text DOM values equal the new signal values after each set.

#### Scenario: Traced requirement 003 holds
- **WHEN** the end-user behavior for signal attributes and text is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Child type alias verification [TEST-ELEM-004]

- **Traces**: `REQ-ELEM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `switch`/`repeat`/newline results as `ElementChildren`, future `DynamicElement` subclass coverage
- **Pass-Criteria**: The traced behavior SHALL hold exactly: switch, repeat, multi-line, and new dynamic results type-check as children.

#### Scenario: Traced requirement 004 holds
- **WHEN** the api behavior for the child alias is exercised through type checking
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Single-branch switch verification [TEST-ELEM-005]

- **Traces**: `REQ-ELEM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; first-matching branch selection, post-mount `on_after_rendering` hook timing, nested `repeat` branch mount/unmount
- **Pass-Criteria**: The traced behavior SHALL hold exactly: only the first matching branch renders; hooks run after mount.

#### Scenario: Traced requirement 005 holds
- **WHEN** the end-user behavior for conditional branches is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Repeat overloads verification [TEST-ELEM-006]

- **Traces**: `REQ-ELEM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; three static overloads matching runtime arity, keyed list reuse, unkeyed list full rebuild, 1-arg `ReactiveDict` static rejection and runtime `TypeError`, 2-arg `ReactiveDict` keyed reuse
- **Pass-Criteria**: The traced behavior SHALL hold exactly: only three overloads exist matching runtime arity; keyed forms reuse persisting nodes; unkeyed form rebuilds all items.

#### Scenario: Traced requirement 006 holds
- **WHEN** the api behavior for repeat overloads is exercised through static type checking and the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Cumulative offsets verification [TEST-ELEM-007]

- **Traces**: `REQ-ELEM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; multi-node dynamic children positioning, trailing sibling preservation, stale replaced-child task cancellation vs reused-key completion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: DOM order equals cumulative offsets; siblings survive; stale tasks never run.

#### Scenario: Traced requirement 007 holds
- **WHEN** the contract behavior for cumulative positioning is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Index base rules verification [TEST-ELEM-008]

- **Traces**: `REQ-ELEM-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; regular container node-owned base, non-zero offset dynamic container ancestor-relative positioning
- **Pass-Criteria**: The traced behavior SHALL hold exactly: regular children index from their node; dynamic children from container position.

#### Scenario: Traced requirement 008 holds
- **WHEN** the contract behavior for index bases is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Re-index consistency verification [TEST-ELEM-009]

- **Traces**: `REQ-ELEM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-zero offset dynamic parent preserving preceding siblings, offset-zero dynamic container invariance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dynamic parents never reset to base zero; offset-zero results unchanged.

#### Scenario: Traced requirement 009 holds
- **WHEN** the contract behavior for re-indexing is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Inline Teleport propagation verification [TEST-ELEM-010]

- **Traces**: `REQ-ELEM-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; inline-fallback `Teleport` single-pass re-indexing, non-teleport dynamic child lazy re-indexing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: inline Teleport subtrees align in the same pass; other dynamics stay lazy.

#### Scenario: Traced requirement 010 holds
- **WHEN** the contract behavior for Teleport propagation is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Shared refresh helper verification [TEST-ELEM-011]

- **Traces**: `REQ-ELEM-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `switch` and `repeat` shared refresh helper execution, new `DynamicElement` subclass helper reuse
- **Pass-Criteria**: The traced behavior SHALL hold exactly: switch, repeat, and new subclasses refresh identically via the shared helper.

#### Scenario: Traced requirement 011 holds
- **WHEN** the contract behavior for synchronous refresh is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Non-blocking Pyodide refresh verification [TEST-ELEM-012]

- **Traces**: `REQ-ELEM-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; Pyodide event-handler scheduled refresh, failed refresh traceback logging, off-browser synchronous completion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser event dispatch schedules completion; failures log; off-browser completes synchronously.

#### Scenario: Traced requirement 012 holds
- **WHEN** the contract behavior for browser refresh dispatch is exercised in a real browser
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Adopt-and-hydrate verification [TEST-ELEM-013]

- **Traces**: `REQ-ELEM-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; matching-tag adoption, unmatched fallback single creation, selective differing-only attribute/text writes, raw-HTML wrapper adoption
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matching nodes adopted once; only differing values written; fallback creates one node.

#### Scenario: Traced requirement 013 holds
- **WHEN** the contract behavior for hydration adoption is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Text-run normalization verification [TEST-ELEM-014]

- **Traces**: `REQ-ELEM-014`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; merged text split and unmerged no-op, UTF-16 astral boundary split, coalesced fragmented nodes, trailing/all-empty nodes, text/tag mismatch halt
- **Pass-Criteria**: The traced behavior SHALL hold exactly: merged runs split at UTF-16 boundaries; mismatches halt with records and no raise.

#### Scenario: Traced requirement 014 holds
- **WHEN** the contract behavior for text normalization is exercised against a real HTML parser
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Node adoption verification [TEST-ELEM-015]

- **Traces**: `REQ-ELEM-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; existing node binding without mount, framework-managed marking, stale attribute removal, selective differing-attribute writes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: adopted node bound and marked; stale removed; differing set; no mount insertion.

#### Scenario: Traced requirement 015 holds
- **WHEN** the contract behavior for node adoption is exercised through the DOM port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Text adoption verification [TEST-ELEM-016]

- **Traces**: `REQ-ELEM-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; matching prerendered text no-op bind, differing text single update on bound node
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matching text writes nothing; differing text updates the bound node once.

#### Scenario: Traced requirement 016 holds
- **WHEN** the contract behavior for text adoption is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Detachment release verification [TEST-ELEM-017]

- **Traces**: `REQ-ELEM-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; handler proxy destruction, reactive callback removal, node reference clearing with DOM node retained
- **Pass-Criteria**: The traced behavior SHALL hold exactly: proxies, callbacks, and references released; the DOM node remains present.

#### Scenario: Traced requirement 017 holds
- **WHEN** the contract behavior for detachment is exercised during patching
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Branch patching verification [TEST-ELEM-018]

- **Traces**: `REQ-ELEM-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; same-tag pairwise adoption, unmatched old removal, non-patchable dynamic pair, differing vs identical static subtree handling
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matching nodes adopted; unmatched removed; differing static subtrees replaced.

#### Scenario: Traced requirement 018 holds
- **WHEN** the contract behavior for branch patching is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Detached-node recovery verification [TEST-ELEM-019]

- **Traces**: `REQ-ELEM-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; externally detached node recovery via tree parent, in-DOM existing parent path, past-end append, unresolvable parent no-op
- **Pass-Criteria**: The traced behavior SHALL hold exactly: detached nodes reinsert via the tree parent; unresolvable parents no-op.

#### Scenario: Traced requirement 019 holds
- **WHEN** the contract behavior for reposition recovery is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Branch structure reuse verification [TEST-ELEM-020]

- **Traces**: `REQ-ELEM-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; shared-structure branch node adoption with deferred hook preservation, differing-structure full removal and recreation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: shared-structure branches adopt nodes; differing branches recreate fully.

#### Scenario: Traced requirement 020 holds
- **WHEN** the contract behavior for conditional reuse is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Event handler propagation verification [TEST-ELEM-021]

- **Traces**: `REQ-ELEM-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; browser-proxied `@click` handler attachment, dispatched click event propagation to Python handler
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a dispatched click invokes the Python handler once with the event.

#### Scenario: Traced requirement 021 holds
- **WHEN** the end-user behavior for event handlers is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Mount state recovery verification [TEST-ELEM-022]

- **Traces**: `REQ-ELEM-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; first mount insert, post-detach placeholder replacement, already-mounted in-DOM skip, mounted-but-detached reinsertion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: insert, replace-placeholder, skip, and reinsert outcomes match each state.

#### Scenario: Traced requirement 022 holds
- **WHEN** the contract behavior for mounting states is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Line-break preservation verification [TEST-ELEM-023]

- **Traces**: `REQ-ELEM-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; framework-managed sibling node preservation, non-managed mismatched node removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: framework-managed siblings survive; unmanaged mismatches are removed.

#### Scenario: Traced requirement 023 holds
- **WHEN** the contract behavior for line-break initialization is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fresh-init preservation verification [TEST-ELEM-024]

- **Traces**: `REQ-ELEM-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; framework-managed sibling preservation on list/branch/markdown-for refresh, non-matching prerendered tag replacement
- **Pass-Criteria**: The traced behavior SHALL hold exactly: following siblings survive refreshes; prerendered tag mismatches recreated.

#### Scenario: Traced requirement 024 holds
- **WHEN** the contract behavior for fresh initialization is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Scheduler-port hydration verification [TEST-ELEM-025]

- **Traces**: `REQ-ELEM-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `AsyncSchedulerPort` task scheduling, in-flight task tracking, completion untracking, failure logging
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unmounted children schedule via the port, track, untrack, and log failures.

#### Scenario: Traced requirement 025 holds
- **WHEN** the contract behavior for scheduler-port hydration is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Suspense scheduler verification [TEST-ELEM-026]

- **Traces**: `REQ-ELEM-026`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; Suspense browser-render port scheduling, Suspense hydration port scheduling, task tracking
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser and hydrate resolutions schedule via the port and remain tracked.

#### Scenario: Traced requirement 026 holds
- **WHEN** the contract behavior for suspense resolution is exercised in a real browser
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Base children collection verification [TEST-ELEM-027]

- **Traces**: `REQ-ELEM-027`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; base-typed uniform subtree recursion without narrowing, leaf element empty non-mutated children collection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: base-typed walks read children without narrowing; leaves stay empty.

#### Scenario: Traced requirement 027 holds
- **WHEN** the api behavior for the children collection is exercised through type checking
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Two-way binding verification [TEST-ELEM-028]

- **Traces**: `REQ-ELEM-028`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; text/number/range/checkbox/radio/select two-way binding, `0` preservation, multiple-select `WebComPyException`, SSR attribute-only render, `:bind` DOM omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each supported element (including `range`) syncs both ways; no `:bind` key reaches the DOM.

#### Scenario: Traced requirement 028 holds

- **WHEN** the api behavior for two-way binding (including `input[type="range"]` with `0` and float values) is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Number conversion verification [TEST-ELEM-029]

- **Traces**: `REQ-ELEM-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `number`/`range` `int`/`float` (`"42"` -> `42.0`), `0`/`0.0`, Option-C DOM/signal/Field state, same-value recovery
- **Pass-Criteria**: SHALL convert `int`/`float` preserving `0`/`0.0`, keep DOM text and signal on bad input with `Field` dirty/invalid, and clear parse error on same valid value.

#### Scenario: Traced requirement 029 holds

- **WHEN** `number` and `range` `:bind` write-back receives `"42"`, `"0"`, `"1.25"`, `"0.0"`, `""`, `"-"`, and `"5"` recovering `Field(Signal(5))`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Binding validation verification [TEST-ELEM-030]

- **Traces**: `REQ-ELEM-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; non-writable signal rejection, element-type mismatch (`bool`/`str`/numeric for `number` and `range`), missing radio static `value`, reactive `type` rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: invalid kind, type (including non-numeric `range`), radio value, and dynamic type each raise `WebComPyException`.

#### Scenario: Traced requirement 030 holds

- **WHEN** the api behavior for binding validation (including `range` with a non-numeric signal) is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Binding rejection verification [TEST-ELEM-031]

- **Traces**: `REQ-ELEM-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; unsupported `option` target rejection, conflicting `value` or textarea text rejection, user handler chaining after write-back
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unsupported targets and conflicts raise; user handlers run after write-back.

#### Scenario: Traced requirement 031 holds
- **WHEN** the api behavior for binding rejection is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Field binding verification [TEST-ELEM-032]

- **Traces**: `REQ-ELEM-032`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Field` two-way binding parity, keystroke `dirty` before write-back, blur `touched` update, `Field` value-type validation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: Field binds like its signal; dirty precedes write-back; touched follows blur.

#### Scenario: Traced requirement 032 holds
- **WHEN** the api behavior for Field binding is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Handler error routing verification [TEST-ELEM-033]

- **Traces**: `REQ-ELEM-033`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; sync handler exception routing, async coroutine exception routing, proxy destruction on element removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync and async errors reach the walk; proxies still destroy on removal.

#### Scenario: Traced requirement 033 holds
- **WHEN** the contract behavior for handler errors is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Dynamic hydration render verification [TEST-ELEM-034]

- **Traces**: `REQ-ELEM-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; neutral matching-content hydration render, pure static-subtree skip, post-hydration switch/repeat reactivity, mounted-skip preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one neutral hydration render each; static elements may skip; post-hydration refresh unchanged.

#### Scenario: Traced requirement 034 holds
- **WHEN** the contract behavior for dynamic hydration renders is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Repeat hydration preservation verification [TEST-ELEM-035]

- **Traces**: `REQ-ELEM-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; first hydration refresh SSR node retention, partial-SSR missing-item creation, post-hydration keyed reconciliation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: first refresh preserves adopted nodes; later mutations reconcile with reuse.

#### Scenario: Traced requirement 035 holds
- **WHEN** the contract behavior for repeat hydration is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Switch branch inheritance verification [TEST-ELEM-036]

- **Traces**: `REQ-ELEM-036`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unchanged-condition SSR branch preservation on first refresh, changed-condition post-hydration branch patching
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unchanged branches are not regenerated; changed branches patch.

#### Scenario: Traced requirement 036 holds
- **WHEN** the contract behavior for switch hydration is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Mismatch records verification [TEST-ELEM-037]

- **Traces**: `REQ-ELEM-037`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; recoverable text/attribute/raw-HTML patching, structural tag/excess-count replacement, owner cid resolution, matching zero-record case
- **Pass-Criteria**: The traced behavior SHALL hold exactly: recoverable classes patch, structural classes repair, records aggregate with owners.

#### Scenario: Traced requirement 037 holds
- **WHEN** the contract behavior for mismatch records is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Teleport block consumption verification [TEST-ELEM-038]

- **Traces**: `REQ-ELEM-038`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; single SSR block consumption, ordinal 0/1 target separation, stale-HTML self-mount fallback, destroyed-teleport block sweep
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each block consumed once; stale HTML self-mounts; destroyed blocks swept.

#### Scenario: Traced requirement 038 holds
- **WHEN** the contract behavior for Teleport hydration is exercised in a real browser
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Signal ownership verification [TEST-ELEM-039]

- **Traces**: `REQ-ELEM-039`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; caller signal/list/dict edge preservation across unmount, framework computed single-owner destruction, observed-props transfer exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: caller values retain edges after unmount; framework computeds detach with zero lingering edges.

#### Scenario: Traced requirement 039 holds
- **WHEN** the contract behavior for signal ownership is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Traversal correctness verification [TEST-ELEM-040]

- **Traces**: `REQ-ELEM-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; 2,000 sequential child appends, zero/multi-node child replacement, reparented subtree owner-component resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: 2,000 appends keep cumulative positions; replacement and reparenting stay correct.

#### Scenario: Traced requirement 040 holds
- **WHEN** the contract behavior for child initialization is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Static-subtree bulk verification [TEST-ELEM-041]

- **Traces**: `REQ-ELEM-041`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bulk DOM creation without Python children or excess trimming, root-only hydration adoption, transparent lazy expansion on child read or mutation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bulk DOM without Python children; root-only adoption; lazy expansion on access.

#### Scenario: Traced requirement 041 holds
- **WHEN** the contract behavior for static subtrees is exercised through the DOM port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: DOM reference verification [TEST-ELEM-042]

- **Traces**: `REQ-ELEM-042`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; bound `ref.element` DOM access, live-layout `BoundingClientRect` floats, unbound `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bound node supports focus; rect floats match live layout; unbound raises.

#### Scenario: Traced requirement 042 holds
- **WHEN** the api behavior for DOM references is exercised against live layout
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Preserve attribute acceptance verification [TEST-ELEM-043]

- **Traces**: `REQ-ELEM-043`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; literal `True` suppression, default-false disabled, wrapper non-inheritance from root, reactive boolean non-extraction
- **Pass-Criteria**: The traced behavior SHALL hold exactly: literal true enables suppression; default off; reactive booleans not extracted.

#### Scenario: Traced requirement 043 holds
- **WHEN** the api behavior for the preserve attribute is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Preserve cleanup skip verification [TEST-ELEM-044]

- **Traces**: `REQ-ELEM-044`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; preserved render external-node retention, unpreserved cleanup, preserved hydration retention, dynamic-element ignore
- **Pass-Criteria**: The traced behavior SHALL hold exactly: preserved elements keep external nodes on render and hydrate; unpreserved clean up.

#### Scenario: Traced requirement 044 holds
- **WHEN** the contract behavior for cleanup suppression is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Nested dynamics verification [TEST-ELEM-045]

- **Traces**: `REQ-ELEM-045`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; repeat-inside-switch branch switching, switch-inside-repeat per-item update, deep nested dynamic isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: repeat-in-switch, switch-in-repeat, and deep nesting update in isolation.

#### Scenario: Traced requirement 045 holds
- **WHEN** the end-user behavior for nested dynamics is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Nested resolution verification [TEST-ELEM-046]

- **Traces**: `REQ-ELEM-046`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; nearest non-dynamic ancestor DOM insertion, parent branch cleanup of nested subscriptions, ordered recursive SSR HTML
- **Pass-Criteria**: The traced behavior SHALL hold exactly: nodes land in the nearest non-dynamic ancestor; cleanup and SSR order hold.

#### Scenario: Traced requirement 046 holds
- **WHEN** the contract behavior for nested resolution is exercised
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Unclaimed prerendered node adoption guard verification [TEST-ELEM-047]

- **Traces**: `REQ-ELEM-047`
- **Tier**: `tier-1`
- **Boundary-Classes**: empty-to-nonempty sibling switch next to adopted element; already-adopted node for element, text, line-break, raw-HTML, Teleport; preserved prerendered marker
- **Pass-Criteria**: New sibling SHALL be distinct ahead of intact adopted sibling; no re-adoption or removal; prerendered marker stays true.

#### Scenario: Traced requirement 047 holds

- **WHEN** an empty-to-nonempty sibling conditional flips next to an adopted prerendered element and each element, leaf, and Teleport node initializes at an index occupied by an already-adopted prerendered node
- **THEN** the new sibling SHALL be distinct, the adopted sibling SHALL remain attached with identical content, no re-adoption or removal SHALL occur, and the prerendered-origin marker SHALL remain true

### Requirement: Lazy webcompy.elements.raw low-level API verification [TEST-ELEM-048]

- **Traces**: `REQ-ELEM-048`
- **Tier**: `tier-1`
- **Boundary-Classes**: uppercase catalog vs `HtmlTags`+`BR`, `TEXT`/dict helpers on `elements.raw`, absent from `elements.__all__`, lazy import, both import orders, custom event binding
- **Pass-Criteria**: `elements.raw` SHALL stay unloaded until accessed, keep one module object, expose uppercase factories and helpers, bind `event("sl-change")`, and stay off `elements`.

#### Scenario: Traced requirement 048 holds

- **WHEN** fresh processes import `webcompy.elements` alone and then access `raw` in both import orders, catalog exports are compared against `HtmlTags` plus `BR`, and `raw.DIV` / `raw.create_element` bind `raw.event("sl-change")`
- **THEN** lazy loading, single module identity, uppercase catalog parity, helper presence, exclusion from `webcompy.elements.__all__` and top-level attributes, and custom event listener registration SHALL match the stated values exactly

### Requirement: SVG and MathML XML namespace propagation verification [TEST-ELEM-049]

- **Traces**: `REQ-ELEM-049`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; HTML-origin `<svg>`/`<math>`, direct `<svg><math>`/`<math><svg>`, `<foreignObject>`, canonical tags, XML case/cross-ns `<a>`, `Component`/`Teleport`
- **Pass-Criteria**: SHALL hold: HTML-origin XML & direct nesting; canonical entry/mismatch; standalone `<foreignObject>` HTML; XML case & cross-ns `<a>` reject; `Component`/remote `Teleport` HTML; `DIV`↔`div`.

#### Scenario: Traced requirement 049 holds

- **WHEN** `<svg>` (mixed-case, `linearGradient` vs `lineargradient` patch, `<a>` (hydrated and patched against HTML `<a>`), static, dynamic, `<foreignObject><div><svg><path>`, uppercase `Element("SVG")` / `Element("FOREIGNOBJECT")` / `Element("MATH")`, standalone `<foreignObject>`, HTML `Element("DIV")` patched to `Element("div")`, `Transition` SVG child, `Component` rendering a `<circle>` child, remote/inline `Teleport`) direct `<svg><math>`, and `<math><mrow><svg>` mount, hydrate (incl. mismatch and SVG `<a>` vs HTML `<a>`), patch (incl. SVG `<a>` vs HTML `<a>`), and render SSR
- **THEN** every node's `namespaceURI`, canonical entry/reset/mismatch tag case, standalone `<foreignObject>` HTML, exact non-HTML case and cross-case patch rejection, nested re-entry, dynamic boundary stop (incl. HTML `<circle>` inside `Component`), adoption/patch check (`DIV`↔`div`, `Transition` SVG child, refusing cross-namespace hydration adoption and patching between SVG `<a>` and HTML `<a>`), direct `<svg><math>` staying SVG (raw case), direct `<math><svg>` staying MathML (raw case), and SSR markup SHALL match pass criteria exactly

### Requirement: Non-HtmlTags XML tag name static typing verification [TEST-ELEM-050]

- **Traces**: `REQ-ELEM-050`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Element` and `webcompy.elements.raw.create_element` called with `"svg"`, `"linearGradient"`, `"mrow"`
- **Pass-Criteria**: SHALL hold: static type checking exits `0` with zero diagnostics on non-`HtmlTags` XML tag names.

#### Scenario: Traced requirement 050 holds

- **WHEN** static type checking inspects `Element` and `create_element` calls with `"svg"`, `"linearGradient"`, and `"mrow"`
- **THEN** zero static type diagnostics SHALL be reported
