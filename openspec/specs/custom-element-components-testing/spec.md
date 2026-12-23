# custom-element-components-testing Specification

## Purpose

Verification specification for custom-element components: each requirement traces exactly one `REQ-CE-*` requirement to deterministic pass criteria. Tier-2 requirements require real browser custom-element registration, connection, attribute, or registry behavior; tier-1 requirements are exercisable without a real browser. No pass criterion uses a wall-clock threshold.

## Requirements

### Requirement: Named component definition verification [TEST-CE-001]

- **Traces**: `REQ-CE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; explicit hyphenated name, PascalCase derived name, lowercased `observed_attributes`, hyphenless invalid name rejection, duplicate observed attribute rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an explicit name is retained, a derived name from `MyCard` equals `my-card`, observed names are retained lowercased, a name without a hyphen raises `WebComPyComponentException`, and duplicate observed names raise `WebComPyComponentException`.

#### Scenario: Traced requirement 001 holds

- **WHEN** components are defined with explicit names, a derived name, observed attributes, an invalid name, and duplicate observed attributes
- **THEN** retained names and observed attributes SHALL equal the expected values and each invalid definition SHALL raise `WebComPyComponentException`

### Requirement: Layout-transparent wrapper verification [TEST-CE-002]

- **Traces**: `REQ-CE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; single `display: contents` default rule, defaults element preceding scoped styles, `display="block"` author override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the `display: contents` rule text occurs once per document, the defaults style element precedes every component scoped style element, and a declared `display` value is present as an author override rule.

#### Scenario: Traced requirement 002 holds

- **WHEN** SSR output and browser head injection are rendered with default and `display="block"` components
- **THEN** rule counts, element order, and override rule text SHALL match the expected values exactly

### Requirement: Single parent-facing node verification [TEST-CE-003]

- **Traces**: `REQ-CE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; single-root wrapper, multi-root ordered children, empty sequence zero children, keyed reorder wrapper identity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: one wrapper element exists per component instance, children equal the returned roots in order, an empty result yields zero children, and keyed reorder preserves one wrapper per item with no inner root lost or overlapped.

#### Scenario: Traced requirement 003 holds

- **WHEN** named components return one root, three roots, no roots, and keyed items that are reordered
- **THEN** wrapper counts, child tags, child order, and per-item wrapper identity SHALL match the expected values exactly

### Requirement: Registration before hydration verification [TEST-CE-004]

- **Traces**: `REQ-CE-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; host-bridge SSR in-place adoption, lazy component first-node registration, server render without registry access, lifecycle codes `1`/`2`/`3`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the hosted definition is registered once before the existing server-rendered node is adopted in place, a lazy component is registered before its first node, server output contains the tag with no registry access, and lifecycle dispatch delivers codes `1`, `2`, and `3` to the bound component.

#### Scenario: Traced requirement 004 holds

- **WHEN** server-rendered markup is hydrated through the host bridge and a lazy named component resolves
- **THEN** node identity SHALL be preserved, registry definitions SHALL occur once per name, and dispatched lifecycle codes SHALL equal the expected sequence

### Requirement: Registry conflict verification [TEST-CE-005]

- **Traces**: `REQ-CE-005`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; matching-metadata reuse, mismatched `observed_attributes` rejection, foreign-library definition rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a second registration with matching metadata returns the identical constructor, a conflicting or foreign definition raises `WebComPyComponentException`, and the pre-existing constructor identity is unchanged after the raise.

#### Scenario: Traced requirement 005 holds

- **WHEN** the same name is registered with matching metadata, different observed attributes, and by a foreign definition
- **THEN** constructor identity SHALL match for the compatible case and SHALL remain unchanged for each rejected case

### Requirement: Document-connection hook verification [TEST-CE-006]

- **Traces**: `REQ-CE-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; connect/disconnect single firing, already-connected adoption single mount, intra-document move coalescing, context vs decorator hook parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: mount and unmount counts are `1` and `1` for connect then disconnect, an already-connected adopted node mounts exactly once, an intra-document move adds zero unmount and zero remount counts, and decorator-registered hooks produce the same counts as context-registered hooks.

#### Scenario: Traced requirement 006 holds

- **WHEN** named components connect, disconnect, hydrate already connected, and move within one document
- **THEN** mount and unmount invocation counts SHALL equal the expected integers at each step

### Requirement: Observed attribute props verification [TEST-CE-007]

- **Traces**: `REQ-CE-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; initial attribute read, `setAttribute` update, attribute removal to `None`, string `"42"`/valueless `""` preservation, no prop-to-attribute reflection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: prop values equal `"dark"`, then `"light"` after `setAttribute`, then `None` after removal, `"42"` and `""` remain strings, dependent content equals the current prop at each step, wrapper identity is unchanged, and a prop change leaves the DOM attribute value unchanged.

#### Scenario: Traced requirement 007 holds

- **WHEN** external JavaScript sets, changes, removes, and creates valueless observed attributes, then application code changes a prop
- **THEN** prop values and dependent content SHALL equal the expected strings or `None` exactly

### Requirement: Binding resource release verification [TEST-CE-008]

- **Traces**: `REQ-CE-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; destroyed-binding attribute/connection callback silence, branch-patching node adoption releasing prior binding with node preserved
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after binding destruction, further attribute changes and queued connection work add zero invocations to the destroyed component, and after adoption of the same node by a new component, the old component adds zero invocations while node identity is preserved.

#### Scenario: Traced requirement 008 holds

- **WHEN** a binding is destroyed and later attribute changes occur, and a new component adopts the same node during branch patching
- **THEN** destroyed-component invocation counts SHALL be unchanged and the adopted node SHALL be the identical node
