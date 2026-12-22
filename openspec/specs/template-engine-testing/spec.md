# template-engine-testing Specification

## Purpose

Verification specification for the template engine: each requirement traces exactly one `REQ-TMPL-*` requirement to deterministic, environment-independent pass criteria asserting exact rendered-tree and HTML equality, without wall-clock thresholds.

## Requirements

### Requirement: Template parsing shall return exactly one root element verification [TEST-TMPL-001]

- **Traces**: `REQ-TMPL-001`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: rendered tree equality holds for the basic tree, surrounding-whitespace skipping, and the one-root rejection. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 001 holds

- **WHEN** a basic tree, a whitespace-surrounded root, multiple roots, and stray text are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Void and self-closing tags shall not open child scope verification [TEST-TMPL-002]

- **Traces**: `REQ-TMPL-002`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: void and self-closing forms produce exactly the stated nodes with no open scope. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 002 holds

- **WHEN** void elements and trailing-slash forms are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Boolean attributes shall preserve value distinction verification [TEST-TMPL-003]

- **Traces**: `REQ-TMPL-003`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bare, valued, and empty-string attributes equal True, the literal string, and the empty string respectively. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 003 holds

- **WHEN** bare, valued, and empty-string attributes are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: HTML comments shall produce no nodes verification [TEST-TMPL-004]

- **Traces**: `REQ-TMPL-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: no node exists for a comment and sibling trees equal the comment-free tree. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 004 holds

- **WHEN** a comment-bearing template is rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Content-bearing raw tags shall be rejected verification [TEST-TMPL-005]

- **Traces**: `REQ-TMPL-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each listed tag raises WebComPyException and the script message names both alternatives. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 005 holds

- **WHEN** each listed raw tag and a script tag are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Text interpolation shall resolve values by kind verification [TEST-TMPL-006]

- **Traces**: `REQ-TMPL-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: produced children equal the stated node kinds for signal, string, element, component, dotted, and None values, and a missing name raises KeyError listing available names. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 006 holds

- **WHEN** signal, string, element, component, None, dotted, and missing text values are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Hyphenated tags shall resolve as components verification [TEST-TMPL-007]

- **Traces**: `REQ-TMPL-007`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: registered, missing-hyphenated, unknown, HTML, and self-closing tag outcomes equal the stated shapes and messages. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 007 holds

- **WHEN** registered, missing, unknown, HTML, and self-closing tags are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Component attributes shall become static or dynamic props verification [TEST-TMPL-008]

- **Traces**: `REQ-TMPL-008`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: props dictionaries equal the stated static, dynamic, converted-name, reactive, and static interpolated values. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 008 holds

- **WHEN** static, dynamic, converted-name, and interpolated props are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Component body shall be passed as the default slot verification [TEST-TMPL-009]

- **Traces**: `REQ-TMPL-009`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default slot output equals the single child and the ordered multi-child fragment. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 009 holds

- **WHEN** single-child and multi-child component bodies are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Attribute interpolation shall be reactive only with signals verification [TEST-TMPL-010]

- **Traces**: `REQ-TMPL-010`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: attribute values equal the stated reactive computed values and static strings for signal, mixed, multiple, None, and expression cases. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 010 holds

- **WHEN** signal, mixed, multiple, static, None, and expression attributes are rendered and updated
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Template expressions shall accept only the safe subset verification [TEST-TMPL-011]

- **Traces**: `REQ-TMPL-011`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: allowed expressions evaluate to the stated texts and each rejected construct raises WebComPyException at compile time. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 011 holds

- **WHEN** allowed, rejected, underscore, and syntactically invalid expressions are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Hole boundaries shall respect nesting and string literals verification [TEST-TMPL-012]

- **Traces**: `REQ-TMPL-012`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: nested-dict and string-brace holes each evaluate as exactly one hole to the stated value. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 012 holds

- **WHEN** nested-dict and string-literal brace holes are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Pipe filters shall apply the built-in registry verification [TEST-TMPL-013]

- **Traces**: `REQ-TMPL-013`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: filter, chained, fallback, and precedence results equal the stated texts and the integer 14. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 013 holds

- **WHEN** simple, argument, chained, fallback, and shadowing filter expressions are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Signal expressions shall re-evaluate reactively verification [TEST-TMPL-014]

- **Traces**: `REQ-TMPL-014`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text updates equal the stated values after each signal change, with pass-through and static cases producing no wrapper. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 014 holds

- **WHEN** arithmetic, pass-through, static, dotted, and mid-expression signal cases are rendered and updated
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Template comments shall be stripped before parsing verification [TEST-TMPL-015]

- **Traces**: `REQ-TMPL-015`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: comment spans produce no nodes in template and Markdown paths and raw-preserved text equals the literal span. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 015 holds

- **WHEN** stripped, spanning, and raw-preserved comments are rendered in both paths
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Raw blocks shall emit literal template syntax verification [TEST-TMPL-016]

- **Traces**: `REQ-TMPL-016`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: raw output equals the literal syntax, inner tags still parse, and an unclosed block raises at compile time. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 016 holds

- **WHEN** literal holes, directives, inner tags, and an unclosed raw block are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Event attributes shall bind context callables verification [TEST-TMPL-017]

- **Traces**: `REQ-TMPL-017`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: event registration equals the callable, missing names raise KeyError, and interpolation and non-callable cases raise WebComPyException. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 017 holds

- **WHEN** bound, missing, interpolated, and non-callable handlers are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Ref attributes shall bind DOM node references verification [TEST-TMPL-018]

- **Traces**: `REQ-TMPL-018`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the bound ref equals the supplied DomNodeRef and interpolation raises WebComPyException. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 018 holds

- **WHEN** a valid ref and an interpolated ref are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Template context shall accept a locals mapping verification [TEST-TMPL-019]

- **Traces**: `REQ-TMPL-019`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the setup local resolves inside the template with exact text equality. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 019 holds

- **WHEN** a template renders with a locals() context from a setup function
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Repeated compilation shall reuse the compiled form verification [TEST-TMPL-020]

- **Traces**: `REQ-TMPL-020`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: two renders of one source produce equal trees through one compiled form. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 020 holds

- **WHEN** one source is rendered twice
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Common indentation shall be removed before parsing verification [TEST-TMPL-021]

- **Traces**: `REQ-TMPL-021`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: indented and unindented sources produce equal trees. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 021 holds

- **WHEN** indented and unindented sources are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Unknown non-hyphenated tags shall remain plain elements verification [TEST-TMPL-022]

- **Traces**: `REQ-TMPL-022`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unknown non-hyphenated tags produce plain elements and hyphenated misses raise listing available names. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 022 holds

- **WHEN** unknown non-hyphenated and hyphenated tags are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Fragments shall render children without a wrapper node verification [TEST-TMPL-023]

- **Traces**: `REQ-TMPL-023`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: fragment children render in order with no wrapper, zero children produce no nodes, and one child renders normally. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 023 holds

- **WHEN** zero-, one-, and many-child fragments render and hydrate
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Conditional blocks shall select branches reactively or statically verification [TEST-TMPL-024]

- **Traces**: `REQ-TMPL-024`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: branch selection equals the stated static and reactive outcomes and a missing endif raises. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 024 holds

- **WHEN** signal, static, expression, mixed-chain, and malformed conditionals are rendered and updated
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Iteration blocks shall expand iterables reactively or statically verification [TEST-TMPL-025]

- **Traces**: `REQ-TMPL-025`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: row values equal the stated reactive, static, dict, element, sliced, and nested outcomes and a missing endfor raises. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 025 holds

- **WHEN** reactive, static, dict, unpacking, sliced, nested, and malformed loops are rendered and updated
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Loop metadata shall reflect current position verification [TEST-TMPL-026]

- **Traces**: `REQ-TMPL-026`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: metadata values equal the stated positions, flags, and lengths before and after each mutation kind. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 026 holds

- **WHEN** static, reactive-list, reactive-dict, and Markdown list-body metadata are rendered and mutated
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Inner loop metadata shall shadow outer metadata verification [TEST-TMPL-027]

- **Traces**: `REQ-TMPL-027`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: inner and user-variable resolutions equal the stated positions and values in each scope. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 027 holds

- **WHEN** nested loops, a user loop variable, and an outside loop name are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Unsupported inheritance directives shall be rejected verification [TEST-TMPL-028]

- **Traces**: `REQ-TMPL-028`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each unsupported directive raises WebComPyException stating it is not supported in both paths. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 028 holds

- **WHEN** extends and block are rendered in template and Markdown paths
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Unknown directives shall be rejected verification [TEST-TMPL-029]

- **Traces**: `REQ-TMPL-029`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a typo raises naming the unknown directive while raw and attribute literals stay unchanged. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 029 holds

- **WHEN** a typo directive, a raw literal, and an attribute literal are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: CSS text shall parse into selector-keyed style dictionaries verification [TEST-TMPL-030]

- **Traces**: `REQ-TMPL-030`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: parsed dictionaries equal the stated selector, nesting, at-rule, keyframe, and comment-free structures. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 030 holds

- **WHEN** selector, pseudo, combinator, nested, at-rule, keyframe, comment, and file-composed CSS are parsed
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: CSS text templates shall resolve holes before parsing verification [TEST-TMPL-031]

- **Traces**: `REQ-TMPL-031`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: factory results equal the stated dictionaries before and after a signal change through reactive wrapping. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 031 holds

- **WHEN** a CSS factory is called before and after a signal change under reactive wrapping
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: CSS text helpers shall be importable from the template package verification [TEST-TMPL-032]

- **Traces**: `REQ-TMPL-032`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: imports resolve to both callable helpers. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 032 holds

- **WHEN** both helpers are imported from the template package
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Block Markdown shall convert to HTML per CommonMark and GFM blocks verification [TEST-TMPL-033]

- **Traces**: `REQ-TMPL-033`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: block HTML equals the stated CommonMark and GFM output for headings, paragraphs, code, lists, containers, breaks, HTML blocks, references, tables, and task items. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 033 holds

- **WHEN** each stated block construct is rendered to HTML
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Inline Markdown shall convert to HTML per CommonMark and GFM inlines verification [TEST-TMPL-034]

- **Traces**: `REQ-TMPL-034`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: inline HTML equals the stated delimiter, code, escape, entity, link, image, and autolink outputs with the stated scheme policy. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 034 holds

- **WHEN** each stated inline construct is rendered to HTML
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown rendering shall return a reactive element tree verification [TEST-TMPL-035]

- **Traces**: `REQ-TMPL-035`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: returned roots equal the stated element or fragment and Markdown bindings update reactively. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 035 holds

- **WHEN** single-root, multi-root, interpolated, wrapped, and component-tag Markdown are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown list-body loops shall merge into one list element verification [TEST-TMPL-036]

- **Traces**: `REQ-TMPL-036`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: list bodies produce one merged list and non-list bodies preserve reactive iteration and conditionals. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 036 holds

- **WHEN** list-body and non-list-body Markdown loops are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Heading identifiers shall be opt-in slugs verification [TEST-TMPL-037]

- **Traces**: `REQ-TMPL-037`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: heading ids equal the stated slugs including dedupe suffixes and preserved existing ids, with none by default. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 037 holds

- **WHEN** enabled, default, duplicate, existing-id, and non-ASCII headings are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Code block components shall be opt-in replacements verification [TEST-TMPL-038]

- **Traces**: `REQ-TMPL-038`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: replaced components equal the stated language and literal text, defaults stay plain, and code stays literal. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 038 holds

- **WHEN** fenced code renders by default, replaced, and with template-like content
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Copyable code blocks shall require code block replacement verification [TEST-TMPL-039]

- **Traces**: `REQ-TMPL-039`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: copyable only takes effect together with code_blocks and then equals enabled on the replacement. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 039 holds

- **WHEN** copyable with and without code_blocks is rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Class maps shall merge classes into matched elements verification [TEST-TMPL-040]

- **Traces**: `REQ-TMPL-040`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: matched elements carry the exact merged class strings and defaults carry only parser classes. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 040 holds

- **WHEN** mapped, pre-classed, and default elements are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Directive-only paragraphs shall be unwrapped verification [TEST-TMPL-041]

- **Traces**: `REQ-TMPL-041`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: directive-only paragraphs lose the wrapper while text-bearing paragraphs keep it. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 041 holds

- **WHEN** directive-only and text-bearing directive paragraphs are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Merged list loops shall update fields without block rebuilds verification [TEST-TMPL-042]

- **Traces**: `REQ-TMPL-042`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: field changes update only the bound text and ordered bodies merge into one list. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 042 holds

- **WHEN** ordered merged bodies render and a field signal changes
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Loop-variable renaming shall isolate each iteration verification [TEST-TMPL-043]

- **Traces**: `REQ-TMPL-043`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: per-iteration values equal their sources, prose is unchanged, and tuple variables both resolve. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 043 holds

- **WHEN** two items, prose mentions, and tuple unpacking render
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Nested and conditional list bodies shall expand per item verification [TEST-TMPL-044]

- **Traces**: `REQ-TMPL-044`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: nested bodies expand per item, static conditionals omit falsy items, and the HTML form stays reactive. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 044 holds

- **WHEN** nested list bodies, per-item conditionals, collection changes, and the HTML form render
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Generated loop keys shall use a reserved prefix verification [TEST-TMPL-045]

- **Traces**: `REQ-TMPL-045`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a user key with the reserved prefix is overwritten by the generated iteration value. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 045 holds

- **WHEN** a user-supplied reserved-prefix key is bound beside a generated key
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Merged list loops shall re-render on collection change verification [TEST-TMPL-046]

- **Traces**: `REQ-TMPL-046`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: collection changes rebuild the merged list and plain iterables remain snapshots. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 046 holds

- **WHEN** reactive appends and plain-list snapshots render
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Colon attributes on HTML elements shall be restricted and validated verification [TEST-TMPL-047]

- **Traces**: `REQ-TMPL-047`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: colon outcomes equal the stated errors for unknown names and wrong types, valid two-way binding, and unaffected components. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 047 holds

- **WHEN** unknown, ref, bind, interpolated, and component colon attributes are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Malformed HTML shall raise descriptive errors verification [TEST-TMPL-048]

- **Traces**: `REQ-TMPL-048`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each malformed input raises WebComPyException naming the stated tags. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 048 holds

- **WHEN** mismatched, unclosed, and stray-tag inputs are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Binding failures shall raise descriptive template errors verification [TEST-TMPL-049]

- **Traces**: `REQ-TMPL-049`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each failure raises WebComPyException at the stated phase naming the stated variable, expression, or type. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 049 holds

- **WHEN** invalid condition, non-iterable loop, and unsupported hole inputs are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Event modifiers shall be rejected verification [TEST-TMPL-050]

- **Traces**: `REQ-TMPL-050`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a modified event name raises WebComPyException naming the full attribute. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 050 holds

- **WHEN** a modified event attribute is rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Compiled forms shall be distinguished by parser identity verification [TEST-TMPL-051]

- **Traces**: `REQ-TMPL-051`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: custom-parser compilation is invoked and never returns the default compiled form for the same source. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 051 holds

- **WHEN** one source compiles through default and counting custom parsers
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown code content shall be protected from template processing verification [TEST-TMPL-052]

- **Traces**: `REQ-TMPL-052`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: code elements contain the literal syntax and never the bound secret value. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 052 holds

- **WHEN** fenced and inline code containing template syntax renders
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Inline nesting shall be order-independent and marker-free verification [TEST-TMPL-053]

- **Traces**: `REQ-TMPL-053`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: nested outputs equal the stated HTML with no marker text and marker-like user text unchanged. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 053 holds

- **WHEN** nested emphasis, strikethrough, and marker-like text render
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown link schemes shall be restricted verification [TEST-TMPL-054]

- **Traces**: `REQ-TMPL-054`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: disallowed schemes produce plain text and allowed schemes produce anchors with exact hrefs. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 054 holds

- **WHEN** disallowed and allowed link schemes render
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown lists shall be lossless and marker-consistent verification [TEST-TMPL-055]

- **Traces**: `REQ-TMPL-055`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: plus lists, continuations, start numbers, and spaced rules equal the stated HTML in direct and loop forms. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 055 holds

- **WHEN** plus lists, continuations, starts, and spaced rules render directly and in loops
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Expression limitations shall reject unsupported constructs verification [TEST-TMPL-056]

- **Traces**: `REQ-TMPL-056`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the tilde operator and Jinja2 test forms raise WebComPyException. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 056 holds

- **WHEN** tilde-operator and Jinja2-test expressions are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Iteration limitations shall follow the value-iteration contract verification [TEST-TMPL-057]

- **Traces**: `REQ-TMPL-057`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dict loops bind values in order and for-else is rejected as malformed. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 057 holds

- **WHEN** dict value loops and for-else structures are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Scoped CSS limitations shall be observable in parsed output verification [TEST-TMPL-058]

- **Traces**: `REQ-TMPL-058`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: parsed output shows the scoped root key, last-wins duplicates, and dropped statement at-rules. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 058 holds

- **WHEN** root selectors, duplicates, and statement at-rules are parsed
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: HTML parsing limitations shall be observable in output verification [TEST-TMPL-059]

- **Traces**: `REQ-TMPL-059`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: lowercased SVG attributes, entity-decoded interpolation, raw remedy, and stripped raw-HTML comments equal the stated outcomes. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 059 holds

- **WHEN** SVG, entity-encoded, raw-block, and raw-HTML comment inputs are rendered
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Signal reads inside called functions shall register dependencies verification [TEST-TMPL-060]

- **Traces**: `REQ-TMPL-060`
- **Tier**: `tier-3`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: text updates after function-internal signal reads and signal-free calls stay static. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 060 holds

- **WHEN** function-call interpolations render and their read signals change
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Markdown segment caching shall apply only to the built-in parser verification [TEST-TMPL-061]

- **Traces**: `REQ-TMPL-061`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: built-in segments render once across repeats and clear evicts, while custom parsers render on every call. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 061 holds

- **WHEN** identical segments render twice through built-in and custom parsers and caches clear
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality

### Requirement: Static subtrees shall render identically to ordinary binding verification [TEST-TMPL-062]

- **Traces**: `REQ-TMPL-062`
- **Tier**: `tier-3`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: static, single-text, empty, component-descendant, boundary, and foreign subtrees equal ordinary-binding output. Rendered HTML and element trees SHALL equal the expected values exactly.

#### Scenario: Traced requirement 062 holds

- **WHEN** static, single-text, empty, component, boundary, and foreign subtrees bind and render on server and client
- **THEN** every stated pass criterion SHALL hold with exact tree and HTML equality
