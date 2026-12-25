# teleport-testing Specification

## Purpose

Verification specification for `teleport`: each requirement traces exactly one `REQ-TELEPORT-*` requirement to deterministic pass criteria. TEST-TELEPORT-001, TEST-TELEPORT-002, TEST-TELEPORT-003, TEST-TELEPORT-005, TEST-TELEPORT-006, TEST-TELEPORT-008, TEST-TELEPORT-009, and TEST-TELEPORT-010 are tier-1: CPython tests with fake ports and server rendering, with the live-client flag set for browser-path cases, and no browser or network. TEST-TELEPORT-004, TEST-TELEPORT-007, and TEST-TELEPORT-011 are tier-2 because marker consumption during hydration and live shared-target anchoring after external DOM changes require the Direct Pyodide browser harness. Async cases drain the fake scheduler or await pending scheduler tasks, with no elapsed-time assertion.

## Requirements

### Requirement: Target-node rendering verification [TEST-TELEPORT-001]

- **Traces**: `REQ-TELEPORT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `to` target mount + signal update, preserved scoped attributes + handlers, empty/non-string `to` `ValueError`
- **Pass-Criteria**: SHALL hold exactly: `Teleport` imports from `webcompy.elements`; a valid `to` mounts children under the target and not under the page root; a signal change updates only the target node; scoped attribute and handler survive; empty or non-string `to` raises `ValueError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a Teleport to `body` mounts with reactive, scoped, and handler-bearing content, its signal changes, and Teleports with empty and non-string `to` are constructed
- **THEN** target placement, logical-position absence, update location, attribute presence, handler firing, and construction errors SHALL match expectations exactly

### Requirement: Single-anchor verification [TEST-TELEPORT-002]

- **Traces**: `REQ-TELEPORT-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; single comment anchor node, constant node count `1` across mutations, stable trailing sibling position
- **Pass-Criteria**: SHALL hold: the logical position holds one comment node with data `webcompy-teleport-anchor` in server and browser-created output, reported node count stays one while the subtree grows and shrinks, trailing sibling position is unchanged, and children exist only under the target.

#### Scenario: Traced requirement 002 holds

- **WHEN** a text node, a Teleport, and another text node render in sequence and the teleported subtree gains and loses nodes in server and live-client modes
- **THEN** anchor node type and data, node count, trailing sibling position, and child location SHALL match expectations exactly

### Requirement: SSR emission verification [TEST-TELEPORT-003]

- **Traces**: `REQ-TELEPORT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default SSR block + anchor, `ssr: False` anchor-only, unresolvable/unsupported selector warning, async setup + fail-fast error, empty block deferred items
- **Pass-Criteria**: SHALL hold: default SSR HTML contains teleported markup under `body` between markers plus the anchor; `ssr: False` emits anchor only; unresolvable or unsupported selectors warn naming the selector with anchor only.

#### Scenario: Traced requirement 003 holds

- **WHEN** server rendering covers default emission, `ssr: False`, unresolvable and unsupported selectors, async setup and error children, and a scheduled task adding items after initial empty emission
- **THEN** HTML placement, marker presence, anchor presence, warning text, propagated error, and deferred item placement SHALL match expectations exactly
- **AND** Async setup is reflected, child errors propagate fail-fast, and deferred items serialize inside an initially empty marker pair.

### Requirement: Block-marker hydration verification [TEST-TELEPORT-004]

- **Traces**: `REQ-TELEPORT-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; percent-encoded marker comments, shared/differing ordinal claim parity, single-claim marker removal, repeated-render single enqueue, missing-marker client fallback
- **Pass-Criteria**: SHALL hold: parsed markers are distinct comments with selector percent-encoded including `-`; server ordinal order equals hydration claim order across shared and differing targets.

#### Scenario: Traced requirement 004 holds

- **WHEN** the browser harness hydrates a page with multiple Teleports to shared and differing targets, parses the SSR output, re-renders the tree server-side, and hydrates a page with a missing marker
- **THEN** marker nodes and encodings, claim order and count, remaining markers, emitted pair count, warning, client-mounted content, and leftover block presence SHALL match expectations exactly
- **AND** Each block is claimed once and markers are removed on claim; repeated rendering enqueues once; a missing marker warns, mounts client-side, and leaves the served block in place.

### Requirement: Rejected server target verification [TEST-TELEPORT-005]

- **Traces**: `REQ-TELEPORT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; rejected mount/subtree/`head` SSR targets, permitted `body` SSR emission, client-mount inner-target resolution
- **Pass-Criteria**: SHALL hold exactly: targets at the app mount container, inside the app subtree, and inside `head` each log a warning naming the selector and emit anchor only with no head content; a `body` target receives emission; the client resolves an app-subtree target normally at mount.

#### Scenario: Traced requirement 005 holds

- **WHEN** server rendering targets the app mount container, an inner app element, and `head`, then a stable `body` target, and client mount resolves the inner target
- **THEN** warning text, anchor-only output, head content absence, body emission, and client placement SHALL match expectations exactly

### Requirement: Missing-target inline fallback verification [TEST-TELEPORT-006]

- **Traces**: `REQ-TELEPORT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; nonexistent selector warning, inline logical-position fallback replacing anchor, zero propagated exceptions
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a selector matching no node at mount logs one warning naming the selector, children render inline at the logical position replacing the anchor, and no exception propagates into the render tree.

#### Scenario: Traced requirement 006 holds

- **WHEN** a Teleport targets a nonexistent selector at mount between surrounding siblings
- **THEN** warning text, inline child position, anchor absence, sibling order, and absence of a propagated exception SHALL match expectations exactly

### Requirement: Shared-target mount-order verification [TEST-TELEPORT-007]

- **Traces**: `REQ-TELEPORT-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; contiguous mount-order blocks across mutations/pending setup, external append/insert/remove stability, empty dynamic-container post-block insertion
- **Pass-Criteria**: SHALL hold: same-target Teleports appear in mount order with contiguous non-interleaved blocks while subtrees grow, shrink, and complete pending async setup; external appends and preceding insertions or removals do not skew blocks.

#### Scenario: Traced requirement 007 holds

- **WHEN** the browser harness mounts Teleports A and B to `body`, mutates both subtrees with one pending, appends and inserts external nodes before the blocks, removes preceding host nodes, and opens a previously empty dynamic-container Teleport
- **THEN** block order and contiguity, pending content placement, empty-Teleport insertion point, and host node presence and order SHALL match expectations exactly
- **AND** A previously empty second Teleport inserts after the first block with following host nodes intact.

### Requirement: Removal cleanup verification [TEST-TELEPORT-008]

- **Traces**: `REQ-TELEPORT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; conditional removal, parent removal + replacement, reactive binding destruction
- **Pass-Criteria**: The traced behavior SHALL hold exactly: condition-false removal, parent removal, and replacement each remove teleported nodes from the target and the anchor from the logical parent, destroy reactive bindings, and leave no Teleport-owned node in the document.

#### Scenario: Traced requirement 008 holds

- **WHEN** mounted Teleports are removed by condition change, parent removal, and replacement, and a removed child signal is then changed
- **THEN** target contents, logical-parent contents, binding effects, and remaining Teleport-owned nodes SHALL match expectations exactly

### Requirement: Stable-target constraint verification [TEST-TELEPORT-009]

- **Traces**: `REQ-TELEPORT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static host mount, external target removal without re-resolution or re-mount
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a Teleport to `body` or another static host node mounts under that node; external removal of the target detaches the content with the target, the target is not re-resolved, and no automatic re-mount into a replacement node occurs.

#### Scenario: Traced requirement 009 holds

- **WHEN** a Teleport mounts under a static host target and external code removes that target node
- **THEN** initial placement, detachment with the removed target, resolution call count, and absence of re-mounted content SHALL match expectations exactly

### Requirement: Distinct-wrapper equality verification [TEST-TELEPORT-010]

- **Traces**: `REQ-TELEPORT-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; equal distinct proxy wrappers in shared bucket, wrapper-tolerant ownership lookups, null-node non-matching
- **Pass-Criteria**: SHALL hold: bindings returning fresh distinct wrappers that compare equal for one underlying node register both Teleports under one shared-target entry in mount order, mounted-node counting and sibling lookups recognize owned nodes, identical nodes compare same.

#### Scenario: Traced requirement 010 holds

- **WHEN** two Teleports resolve the same target through bindings returning fresh wrappers, and node comparisons run for identical, wrapped, and null node pairs
- **THEN** registry entry identity and order, owned-node recognition, and each comparison result SHALL match expectations exactly
- **AND** A null node compares same as no other node, including another null node.

### Requirement: Remote-target sibling preservation verification [TEST-TELEPORT-011]

- **Traces**: `REQ-TELEPORT-011`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; host text/script/element preservation across element/text/`br` children, dynamic-container zero-mismatch host text, inline-fallback handling + zero leftover comments
- **Pass-Criteria**: SHALL hold: remote mount, hydration, and refresh preserve pre-existing host text, script, and element siblings for element, text, and line-break children.

#### Scenario: Traced requirement 011 holds

- **WHEN** the browser harness mounts and hydrates remote Teleports with element, text, and line-break children and dynamic containers into targets holding host siblings, opens an initially empty modal Teleport, and claims an SSR block
- **THEN** host sibling identity, text, and order, absence of removals and recorded mismatches, host script presence, inline-fallback placement, and remaining comments SHALL match expectations exactly
- **AND** Dynamic-container hydration leaves host text siblings unchanged with no mismatch recorded; inline fallback uses normal handling; no block comments remain after SSR claim.

### Requirement: Async component Teleport anchor adoption and SSR block claim verification [TEST-TELEPORT-012]

- **Traces**: `REQ-TELEPORT-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: async component Teleport against SSR anchor and block (empty and non-empty); missing-target inline fallback; client navigation without SSR anchor
- **Pass-Criteria**: SHALL reuse SSR anchor with zero node-count mismatches, removed block markers, and no duplicate target nodes; fallback renders inline; navigation adds one anchor.

#### Scenario: Traced requirement 012 holds

- **WHEN** async components render Teleports for empty and non-empty SSR blocks, missing-target inline fallback, and client navigation without a prerendered anchor
- **THEN** anchor identity, zero node-count mismatches, removed block markers, single target content, inline fallback placement, and preserved foreign siblings SHALL hold exactly
